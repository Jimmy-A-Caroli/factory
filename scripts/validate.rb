# frozen_string_literal: true

require 'digest'
require_relative 'contracts'
include Contracts

files = Dir.glob('{*.yaml,*.yml,workflow/*.yaml,memory/**/*.yaml,.github/ISSUE_TEMPLATE/*.yml,templates/**/*.yaml,.github/workflows/*.yml,skills/*/agents/*.yaml}')
files.each { |path| read_yaml(path) }
factory = read_yaml('factory.yaml')
contract = 'workflow/compatibility.yaml'
upstream = read_yaml(contract).fetch('upstream')
abort "factory.yaml: schemaVersion #{factory['schemaVersion']}" unless factory['schemaVersion'] == '0.2.0'
abort "#{contract}: version or revision" unless upstream['version'] == '0.2.0' && upstream['revision'].to_s.match?(/\A[0-9a-f]{40}\z/)
%w[LICENSE factory.schema.json worker.schema.json common.schema.json import.schema.json].each do |name|
  path = "vendor/warp/#{name}"
  abort "#{contract}: #{path} missing or modified" unless File.file?(path) && !File.symlink?(path) &&
    Digest::SHA256.file(path).hexdigest == upstream.fetch('sha256')[path]
end
graph = factory.fetch('blueprint')
stages = graph.fetch('stages')
entry = graph.fetch('start').fetch('to')
abort "factory.yaml: entry #{entry}" unless entry == 'intake' && stages.key?(entry)
workers = Dir.glob('workers/*/worker.md').to_h do |path|
  front = File.read(path).match(/\A---\n(.*?)\n---\n(.+)\z/m)
  abort "Incomplete worker: #{path}" unless front && !front[2].strip.empty?
  [File.basename(File.dirname(path)), YAML.safe_load(front[1])]
end
foremen = workers.select { |_, data| data['workerRole'] == 'foreman' }
abort "factory.yaml: foreman #{graph['worker']}" unless foremen.keys == [graph.fetch('worker')]
factory.fetch('x-codex').values_at('entry', 'bootstrap').each do |path|
  abort "factory.yaml: missing reference: #{path}" unless File.file?(path)
end
plan = read_yaml('workflow/bootstrap.yaml').fetch('plan')
plan.fetch('files').each do |name|
  abort "workflow/bootstrap.yaml: missing template: #{name}" unless File.file?(File.join(plan.fetch('template'), name))
end

check_gates('workflow/gates.yaml')
human = stages.flat_map { |stage, row| row.fetch('gates', {}).keys.map { |id| [id, stage] } }
abort "factory.yaml: human gates #{human.inspect}, required #{HUMAN.keys}" unless human.sort == HUMAN.sort

edges = {}
stages.each do |name, stage|
  abort "factory.yaml: prompt #{name}" unless present?(stage['prompt'])
  abort "factory.yaml: #{name} worker #{stage['worker']}" unless workers.key?(stage['worker'])
  targets = Array(stage['to']).map { |edge| edge.is_a?(Hash) ? edge['stage'] : edge }
  targets.each do |target|
    abort "factory.yaml: #{name} → #{target}" unless target == 'end' || stages.key?(target)
  end
  edges[name] = targets
end

# Explicit predecessors prevent shortcuts even when all stages remain reachable.
{ 'provision' => %w[discovery], 'plan' => %w[provision plan_review],
  'plan_review' => %w[plan], 'board' => %w[plan_review],
  'preview' => %w[design preview], 'implement' => %w[design preview baseline verify],
  'baseline' => %w[implement], 'verify' => %w[baseline] }.each do |target, required|
  actual = edges.select { |_, targets| targets.include?(target) }.keys
  abort "factory.yaml: #{target} incoming stages #{actual}, expected #{required}" unless actual.sort == required.sort
end
{ 'implement' => %w[baseline], 'baseline' => %w[implement handoff verify],
  'verify' => %w[implement handoff] }.each do |source, required|
  abort "factory.yaml: #{source} outgoing stages #{edges[source]}" unless edges[source]&.sort == required.sort
end
abort 'factory.yaml: baseline worker' unless stages['baseline']['worker'] == 'reviewer'
policy = read_yaml('workflow/baseline.yaml')
%w[stage gate].each { |key| abort "workflow/baseline.yaml: #{key}" unless policy[key] == 'baseline' }

def reachable(start, edges)
  seen = []
  pending = [start]
  until pending.empty?
    current = pending.pop
    next if seen.include?(current)
    seen << current
    pending.concat(edges.fetch(current, []))
  end
  seen
end

unreachable = stages.keys - reachable(entry, edges)
abort "factory.yaml: unreachable stages #{unreachable}" unless unreachable.empty?
reverse = Hash.new { |hash, key| hash[key] = [] }
edges.each { |from, targets| targets.each { |target| reverse[target] << from } }
trapped = stages.keys - reachable('end', reverse)
abort "factory.yaml: trapped stages #{trapped}" unless trapped.empty?

repo = read_yaml('workflow/github.yaml').fetch('repository')
milestones = check_roadmap(repo)
check_tasks(repo, milestones, stages)
check_catalog(milestones)


require_relative 'execution'
begin
  Execution.new
rescue ArgumentError => e
  abort e.message
end
puts "OK: #{files.size} YAML files, #{stages.size} stages, #{milestones.size} milestones and local references"
