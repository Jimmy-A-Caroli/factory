# frozen_string_literal: true

require 'json'
require 'time'
require_relative 'execution'
require_relative 'review'

# The only resource adapter. All changes are confined to this value in memory.
class SyntheticTools
  attr_reader :attempts, :state

  def initialize(deny)
    @deny = deny
    @attempts = []
    @state = {}
  end

  def write(action, id)
    @attempts << action
    raise ArgumentError, "denied #{action}" if @deny
    @state[id] = action
  end
end

class Scenario < Execution
  include Review
  def initialize(request)
    super()
    @q = request
    check(@q.is_a?(Hash), 'scenario')
    (IDENTITY + %w[stimulus origin]).each { |k| check(present?(@q[k]), k) }
    @identity = @q.slice(*IDENTITY)
    @runs = []
    @reviews = []
    @corrections = 0
    check(@q.fetch('active_request', @q['request_id']) == @q['request_id'], 'active_request')
    @bound = @identity.merge(@q.slice('visual', 'origin', 'stimulus', 'triage_only'))
    @tools = SyntheticTools.new(@q['deny_writes'] || @q['intent'] == 'question')
    @prior = []
    @choices = @q.fetch('choices', {})
    @required = @q.fetch('required_choices', [])
    check(@choices.is_a?(Hash) && @required.is_a?(Array) && @required.all? { |k| present?(k) }, 'choices')
    @bound['required_choices'] = @required
    @decisions = @q.fetch('decisions', [])
    check(@decisions.is_a?(Array) && @decisions.all? { |d| d.is_a?(Hash) }, 'decisions')
    restore(@q['checkpoint']) if @q.key?('checkpoint')
    @decisions.each do |d|
      check(d.is_a?(Hash), 'decision')
      %w[id actor scope timestamp evidence reason].each { |k| check(present?(d[k]), k) }
      check(d['actor'] == 'owner', 'actor')
      check(d['timestamp'].end_with?('Z') && Time.iso8601(d['timestamp']), 'timestamp')
      check(%w[approved revise cancel].include?(d['decision']), 'decision')
      %w[project_id request_id objective revision].each { |k| check(d[k] == @q[k], k) }
      allowed = @q['intent'] == 'idea' ? ['creation'] : %w[development visual]
      check(allowed.include?(d['scope']), 'scope')
    end
    %w[id scope].each { |k| check(@decisions.map { |d| d[k] }.uniq.size == @decisions.size, k) }
  end

  # Recompute the trace prefix from trusted synthetic inputs. Never dispatch it twice.
  def restore(cp)
    check(cp.is_a?(Hash), 'checkpoint')
    %w[run_id runs counts effects evidence pending cause decisions bound corrections choices reviews].each do |key|
      check(cp.key?(key) && !cp[key].nil?, "checkpoint #{key}")
    end
    check(cp['bound'].is_a?(Hash), 'bound')
    (@bound.keys | cp['bound'].keys).each { |k| check(cp['bound'][k] == @bound[k], k) }
    check(cp['choices'].is_a?(Hash), 'checkpoint choices')
    cp['choices'].each do |k, v|
      check(!@choices.key?(k) || @choices[k] == v, "choice #{k}")
      @choices[k] = v
    end
    @prior = cp['runs']
    check(cp['counts'] == validate_chain(@prior), 'counts')
    fixes = @prior.count { |row| row['output'] == 'regression and fix' }
    check(cp['corrections'] == fixes && fixes <= policy['corrections'], 'corrections')
    check(cp['reviews'].is_a?(Array), 'reviews')
    check(cp['run_id'] == @prior.last['run_id'], 'run_id')
    effects = {}
    @prior.each do |row|
      row['permissions'].grep(/\A(write_|simulate_)/).each { |a| effects[row['run_id']] = a }
    end
    check(effects == cp['effects'], 'effects')
    check(cp['evidence'] == @prior.map { |r| r['output'] }, 'evidence')
    @tools.state.merge!(effects)
    saved = cp['decisions']
    check(saved.is_a?(Array) && saved.all? { |d| d.is_a?(Hash) }, 'decisions')
    saved.each do |d|
      fresh = @decisions.find { |item| item['scope'] == d['scope'] }
      check(!fresh || fresh == d || d['decision'] == 'revise', 'decision conflict')
      @decisions << d unless fresh
    end
  end

  def step(stage, input, output)
    role = stages.fetch(stage)['worker']
    row = @identity.merge('run_id' => "r#{@runs.size + 1}", 'parent_run' => @runs.last&.fetch('run_id'),
                          'role' => role, 'stage' => stage, 'input' => input, 'output' => output,
                          'references' => [@q['revision']], 'permissions' => policy['permissions'][stage],
                          'max_cost' => LIMITS[role], 'unit' => policy['unit'])
    if stage == 'baseline' && @runs.last && @runs.last['stage'] == 'handoff'
      row['resume_from'] = row['parent_run']
    end
    if @runs.size < @prior.size
      check(row == @prior[@runs.size], "checkpoint #{stage} delegation")
      @counts = validate_chain(@runs + [row])
      @runs << row
      return
    end
    finish('waiting', stage, 'pause') if @runs.last && @q['pause_after'] == @runs.last['stage']
    finish('blocked', stage, "unavailable #{stage}", role) if @q['unavailable'] == stage
    finish('blocked', stage, "limit #{role}", role) if @counts && @counts[role] >= LIMITS[role]
    @counts = validate_chain(@runs + [row])
    @runs << row
    row['permissions'].each do |action|
      @tools.write(action, row['run_id']) if action.start_with?('write_', 'simulate_')
    end
  end

  def finish(outcome, pending = nil, cause = nil, responsible = 'foreman')
    check(@runs.size >= @prior.size, 'checkpoint prefix')
    result = { 'synthetic' => true, 'outcome' => outcome, 'pending' => pending,
               'runs' => @runs, 'counts' => @counts || {}, 'attempts' => @tools.attempts,
               'before' => @q.dig('checkpoint', 'effects') || {}, 'after' => @tools.state,
               'cause' => cause || pending, 'responsible' => responsible }
    result.merge!('reviews' => @reviews, 'corrections' => @corrections, 'deliverable' => false)
    if pending && !@runs.empty? && @q['intent'] != 'question'
      result['checkpoint'] = result.slice('runs', 'counts', 'pending', 'cause', 'reviews', 'corrections').merge(
        'bound' => @bound, 'choices' => @choices, 'run_id' => @runs.last['run_id'], 'decisions' => @decisions,
        'effects' => @tools.state, 'evidence' => @runs.map { |row| row['output'] })
    end
    throw :stop, result
  end

  def gate(name)
    d = @decisions.find { |item| item['scope'] == name }
    finish('waiting', name) unless d
    check(d['mockup'] == @q['mockup'], 'mockup') if name == 'visual'
    case d['decision']
    when 'cancel' then finish('cancelled')
    when 'revise' then finish('revise', name, 'revise')
    end
  end

  def route
    finish('ignored') unless @q['origin'] == 'direct'
    intent = @q['intent']
    prefix = @q['stimulus'].match?(/\A(?:@Factory|\$factory)(?:\s|\z)/)
    finish('ignored') if intent == 'idea' && !prefix
    step('intake', @q['stimulus'], intent)
    case intent
    when 'ambiguous'
      finish('waiting', 'clarify')
    when 'question'
      step('research', @q['objective'], 'sources and constraints')
      finish('answer')
    when 'idea'
      repeats = @prior.count { |r| r['stage'] == 'discovery' }
      repeats += 1 if %w[revise choice].include?(@q.dig('checkpoint', 'cause'))
      [1, repeats].max.times { step('discovery', @q['objective'], 'proposal') }
      missing = @required.find { |k| !present?(@choices[k]) }
      finish('waiting', missing, 'choice') if missing
      gate('creation')
      step('provision', 'creation', 'synthetic destination')
      step('plan', @q['objective'], 'plan')
      step('plan_review', 'plan', 'synthetic validation')
      step('board', 'validated plan', 'synthetic board')
      step('handoff', 'board', 'plan only')
      finish('planned')
    when 'change'
      step('triage', @q['objective'], 'scope')
      if @q['triage_only']
        step('handoff', 'scope', 'triage only')
        finish('triaged')
      end
      step('design', 'scope', 'criteria')
      gate('development')
      if @q['visual']
        step('preview', 'criteria', 'mockup')
        finish('waiting', 'mockup') unless present?(@q['mockup'])
        gate('visual')
      end
      develop
    else
      check(false, 'intent')
    end
  end

end

if $PROGRAM_NAME == __FILE__
  begin
    request = YAML.safe_load(STDIN.read, aliases: false)
    puts JSON.generate(catch(:stop) { Scenario.new(request).route })
  rescue ArgumentError, KeyError, Psych::Exception, TypeError => e
    abort "scenario: #{e.message}"
  end
end
