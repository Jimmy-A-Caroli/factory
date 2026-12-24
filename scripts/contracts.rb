# frozen_string_literal: true

require 'yaml'
require 'tsort'

# The local profile is deliberately narrower than Warp's set of valid blueprints.
module Contracts
  HUMAN = { 'creation' => 'discovery', 'development' => 'design', 'visual' => 'preview' }.freeze
  TECHNICAL = { 'planning' => 'plan_review', 'baseline' => 'baseline', 'verification' => 'verify' }.freeze
  GATES = HUMAN.merge(TECHNICAL).freeze
  PLAN = 'workflow/milestones.yaml'
  TASKS = 'workflow/tasks.yaml'
  CATALOG = 'templates/catalog.yaml'

  def read_yaml(path)
    document = Psych.parse_file(path)
    visit = lambda do |node|
      if node.is_a?(Psych::Nodes::Mapping)
        keys = node.children.each_slice(2).map { |key, _| key.value }
        duplicate = keys.group_by(&:itself).find { |_, entries| entries.size > 1 }
        abort "#{path}: chiave duplicata #{duplicate.first}" if duplicate
      end
      Array(node.children).each { |child| visit.call(child) } if node.respond_to?(:children)
    end
    visit.call(document)
    YAML.safe_load(File.read(path), aliases: false)
  rescue Psych::Exception => error
    abort "#{path}: #{error.message}"
  end

  def present?(value)
    value.is_a?(String) && !value.strip.empty?
  end

  def index(rows, file, field)
    abort "#{file}: #{field} assente" unless rows.is_a?(Array) && !rows.empty?
    rows.each_with_object({}) do |row, result|
      id = row['id'] if row.is_a?(Hash)
      abort "#{file}: #{field} id mancante" unless present?(id)
      abort "#{file}: #{field} id duplicato #{id}" if result.key?(id)
      result[id] = row
    end
  end

  def criteria(row, field, file)
    list = row[field]
    abort "#{file}: #{row['id']} #{field}" unless list.is_a?(Array) && !list.empty? && list.all? { |s| present?(s) }
  end

  def check_gates(path)
    gates = index(read_yaml(path)['gates'], path, 'gates')
    GATES.each do |id, stage|
      gate = gates[id]
      valid = gate && gate['stage'] == stage && (gate['kind'] == 'technical') == TECHNICAL.key?(id)
      abort "#{path}: gate #{id} richiesto in #{stage}" unless valid
      expected = HUMAN.key?(id) ? %w[approved revise cancel] : %w[passed failed]
      expected << 'blocked' if %w[baseline verification].include?(id)
      abort "#{path}: #{id} outcomes" unless gate['outcomes'].is_a?(Array) && gate['outcomes'].sort == expected.sort
    end
    extra = gates.keys - GATES.keys
    abort "#{path}: gate sconosciuti #{extra.join(', ')}" unless extra.empty?
  end

  def issue_url?(url, repo)
    url.is_a?(String) && url.match?(%r{\Ahttps://github\.com/#{Regexp.escape(repo)}/issues/[1-9]\d*\z})
  end

  def check_roadmap(repo)
    plan = read_yaml(PLAN)
    abort "#{PLAN}: repository #{plan['repository']}" unless plan['repository'] == repo
    milestones = index(plan['milestones'], PLAN, 'milestones')
    seen = {}
    milestones.each do |id, row|
      url = row['issue']
      abort "#{PLAN}: #{id} issue #{url}" unless issue_url?(url, repo) && !seen[url]
      seen[url] = true
      criteria(row, 'exit_criteria', PLAN)
      deps = row['depends_on']
      unless deps.is_a?(Array) && deps.uniq == deps && (deps - milestones.keys).empty?
        abort "#{PLAN}: #{id} depends_on #{deps.inspect}"
      end
      { 'entry_gate' => 'A', 'exit_gate' => 'B' }.each do |field, suffix|
        gate = row[field]
        abort "#{PLAN}: #{id} #{field}" unless gate.is_a?(Hash) && gate['id'] == "#{id}-#{suffix}" && present?(gate['decision'])
      end
      index(row['submilestones'], PLAN, id).each do |child, item|
        abort "#{PLAN}: #{id} sotto-milestone #{child}" unless child.match?(/\A#{Regexp.escape(id)}\.[1-9]\d*\z/)
        %w[title task proof].each { |key| abort "#{PLAN}: #{child} #{key}" unless present?(item[key]) }
      end
      next unless row.key?('design')
      path = row['design']
      unless Dir.glob('workflow/*.yaml').include?(path) && read_yaml(path)['milestone'] == id
        abort "#{PLAN}: #{id} design #{path}"
      end
    end
    TSort.tsort(milestones.keys.method(:each), lambda { |id, &block| milestones[id]['depends_on'].each(&block) })
    milestones
  rescue TSort::Cyclic => error
    abort "#{PLAN}: ciclo #{error.message}"
  end

  def check_tasks(repo, milestones, stages)
    doc = read_yaml(TASKS)
    index(doc['tasks'], TASKS, 'tasks').each do |id, task|
      { 'stage' => stages.keys, 'state' => doc['states'], 'type' => doc['types'],
        'milestone' => milestones.keys }.each do |field, allowed|
        abort "#{TASKS}: #{id} #{field} #{task[field]}" unless allowed.include?(task[field])
      end
      criteria(task, 'acceptance', TASKS)
      abort "#{TASKS}: #{id} issue #{task['issue']}" unless issue_url?(task['issue'], repo)
      abort "#{TASKS}: #{id} memory_refs" unless task['memory_refs'].is_a?(Array)
      task['memory_refs'].each do |ref|
        unless present?(ref) && ref.start_with?('memory/') && File.file?(ref) &&
               File.realpath(ref).start_with?(File.realpath('.') + '/memory/')
          abort "#{TASKS}: #{id} memoria #{ref}"
        end
      end
    end
  end

  def check_catalog(milestones)
    doc = read_yaml(CATALOG)
    abort "#{CATALOG}: milestone #{doc['milestone']}" unless milestones.key?(doc['milestone'])
    families = index(doc['families'], CATALOG, 'families')
    index(doc['profiles'], CATALOG, 'profiles').each do |id, profile|
      criteria(profile, 'modules', CATALOG)
      missing = profile['modules'] - families.keys
      abort "#{CATALOG}: #{id} moduli #{missing.join(', ')}" unless missing.empty?
    end
  end
end
