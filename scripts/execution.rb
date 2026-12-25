# frozen_string_literal: true

require_relative 'contracts'

# Shared by the static validator and the offline scenario runner.
class Execution
  include Contracts
  FILE = 'workflow/execution.yaml'
  LIMITS = { 'foreman' => 12, 'researcher' => 2, 'task-worker' => 3, 'reviewer' => 6 }.freeze
  RIGHTS = { 'foreman' => %w[read simulate_create simulate_board show_mockup],
             'researcher' => %w[read], 'task-worker' => %w[write_plan write_task test],
             'reviewer' => %w[read test] }.freeze
  IDENTITY = %w[project_id request_id intent objective revision].freeze
  attr_reader :policy, :stages

  def initialize
    @policy = read_yaml(FILE)
    @stages = read_yaml('factory.yaml').dig('blueprint', 'stages')
    check(@policy.is_a?(Hash) && @policy['version'] == 1, 'version')
    check(@policy['unit'] == 'invocations' && @policy['corrections'] == 2, 'unit/corrections')
    check(@policy['limits'] == LIMITS, "limits #{LIMITS.keys.join(' ')}")
    rights = @policy['permissions']
    check(rights.is_a?(Hash) && rights.keys.sort == stages.keys.sort, 'permissions/stage')
    grants = { 'simulate_create' => 'provision', 'simulate_board' => 'board', 'show_mockup' => 'preview',
               'write_plan' => 'plan', 'write_task' => 'implement' }
    stages.each do |stage, row|
      list = rights[stage]
      allowed = RIGHTS.fetch(row['worker'], [])
      grants.each do |action, target|
        check(list.is_a?(Array) && list.include?(action) == (target == stage), "#{stage} permissions #{action}")
      end
      check(list.is_a?(Array) && list.uniq == list && (list - allowed).empty?, "#{stage} permissions")
    end
    examples = policy['examples']
    validate_chain(examples)
    check(examples.map { |r| r['role'] }.uniq.sort == LIMITS.keys.sort, 'examples role coverage')
    (LIMITS.keys.map { |r| "workers/#{r}/worker.md" } + ['skills/factory/SKILL.md']).each do |path|
      check(File.read(path).include?(FILE), "#{path} contract reference")
    end
  end

  def check(ok, field)
    raise ArgumentError, "#{FILE}: #{field} invalid or inconsistent" unless ok
  end

  def targets(stage)
    Array(stages.fetch(stage)['to']).map { |edge| edge.is_a?(Hash) ? edge['stage'] : edge }
  end

  def validate_chain(rows)
    check(rows.is_a?(Array) && !rows.empty?, 'runs')
    ids = {}
    counts = Hash.new(0)
    rows.each_with_index do |row, i|
      check(row.is_a?(Hash), "run #{i}")
      id = row['run_id']
      label = "run #{i} #{id}"
      (IDENTITY + %w[run_id role stage input output]).each { |k| check(present?(row[k]), "#{label} #{k}") }
      check(!ids[id], "#{label} duplicate run_id")
      ids[id] = true
      prev = i.zero? ? nil : rows[i - 1]
      check(row.key?('parent_run') && row['parent_run'] == prev&.fetch('run_id'), "#{label} parent_run")
      IDENTITY.each { |k| check(row[k] == rows.first[k], "#{label} #{k}") }
      stage, role = row.values_at('stage', 'role')
      check(stages.dig(stage, 'worker') == role, "#{label} role/stage")
      # A closed segment may resume only its suspended Baseline, outside the blueprint.
      if row['resume_from']
        check(i >= 2 && prev['stage'] == 'handoff' && prev['output'] == 'blocked' &&
              rows[i - 2]['stage'] == 'baseline' && rows[i - 2]['output'] == 'blocked' &&
              row['resume_from'] == prev['run_id'] && stage == 'baseline' &&
              rows[i - 2]['input'] == row['input'], "#{label} resume_from")
      else
        check(prev ? targets(prev['stage']).include?(stage) : stage == 'intake', "#{label} stage transition")
      end
      refs = row['references']
      check(refs.is_a?(Array) && !refs.empty? && refs.all? { |s| present?(s) }, "#{label} references")
      check(row['permissions'] == policy['permissions'][stage], "#{label} permissions")
      check(row['unit'] == policy['unit'], "#{label} unit")
      counts[role] += 1
      check(row['max_cost'] == LIMITS[role] && counts[role] <= LIMITS[role], "#{label} max_cost #{role}")
    end
    counts
  end
end
