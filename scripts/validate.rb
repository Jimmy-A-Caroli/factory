require 'yaml'
require 'digest'

def read_yaml(path)
  document = Psych.parse_file(path)
  visit = lambda do |node|
    if node.is_a?(Psych::Nodes::Mapping)
      keys = node.children.each_slice(2).map { |key, _| key.value }
      raise "Chiavi duplicate in #{path}" unless keys.uniq == keys
    end
    Array(node.children).each { |child| visit.call(child) } if node.respond_to?(:children)
  end
  visit.call(document)
  YAML.safe_load(File.read(path), aliases: false)
end

files = Dir.glob('{*.yaml,*.yml,workflow/*.yaml,memory/**/*.yaml,.github/ISSUE_TEMPLATE/*.yml,templates/project/*.yaml,skills/*/agents/*.yaml}')
files.each { |path| read_yaml(path) }
factory = read_yaml('factory.yaml')
contract = 'workflow/compatibility.yaml'
upstream = read_yaml(contract).fetch('upstream')
abort "factory.yaml: schemaVersion #{factory['schemaVersion']}" unless factory['schemaVersion'] == '0.2.0'
abort "#{contract}: versione o revisione" unless upstream['version'] == '0.2.0' && upstream['revision'].to_s.match?(/\A[0-9a-f]{40}\z/)
%w[LICENSE factory.schema.json worker.schema.json common.schema.json import.schema.json].each do |name|
  path = "vendor/warp/#{name}"
  abort "#{contract}: #{path} assente o alterato" unless File.file?(path) && !File.symlink?(path) &&
    Digest::SHA256.file(path).hexdigest == upstream.fetch('sha256')[path]
end
graph = factory.fetch('blueprint')
stages = graph.fetch('stages')
entry = graph.fetch('start').fetch('to')
raise 'Ingresso assente' unless stages.key?(entry)
workers = Dir.glob('workers/*/worker.md').to_h do |path|
  front = File.read(path).match(/\A---\n(.*?)\n---\n(.+)\z/m)
  raise "Worker incompleto: #{path}" unless front && !front[2].strip.empty?
  [File.basename(File.dirname(path)), YAML.safe_load(front[1])]
end
foremen = workers.select { |_, data| data['workerRole'] == 'foreman' }
raise 'Foreman incoerente' unless foremen.keys == [graph.fetch('worker')]
factory.fetch('x-codex').values_at('entry', 'bootstrap').each do |path|
  raise "Riferimento assente: #{path}" unless File.file?(path)
end
plan = read_yaml('workflow/bootstrap.yaml').fetch('plan')
plan.fetch('files').each do |name|
  raise "Modello assente: #{name}" unless File.file?(File.join(plan.fetch('template'), name))
end
edges = {}
stages.each do |name, stage|
  raise "Prompt assente: #{name}" unless stage['prompt']
  raise "Worker assente: #{name}" unless workers.key?(stage.fetch('worker'))
  targets = Array(stage.fetch('to')).map { |edge| edge.is_a?(Hash) ? edge.fetch('stage') : edge }
  targets.each { |target| raise "Destinazione sconosciuta #{target}" unless target == 'end' || stages.key?(target) }
  edges[name] = targets
end
seen = []
pending = [entry]
until pending.empty?
  current = pending.pop
  next if seen.include?(current)
  seen << current
  pending.concat(edges.fetch(current, []))
end
raise 'Fine irraggiungibile' unless seen.include?('end')
raise 'Fasi non raggiungibili' unless (stages.keys - seen).empty?
can_finish = ['end']
loop do
  expanded = can_finish | edges.select { |_, targets| (targets & can_finish).any? }.keys
  break if expanded == can_finish
  can_finish = expanded
end
raise 'Fase senza percorso di uscita' unless (stages.keys - can_finish).empty?
gates = read_yaml('workflow/gates.yaml').fetch('gates')
gates.each do |gate|
  raise "Fase gate sconosciuta #{gate['id']}" unless stages.key?(gate.fetch('stage'))
end
human = gates.reject { |g| g['kind'] == 'technical' }.map { |g| [g['stage'], g['id']] }
defined = stages.flat_map { |name, stage| stage.fetch('gates', {}).keys.map { |id| [name, id] } }
raise 'Gate umani incoerenti' unless human.sort == defined.sort
read_yaml('workflow/tasks.yaml').fetch('tasks').each do |task|
  raise 'Fase task sconosciuta' unless stages.key?(task.fetch('stage'))
  task.fetch('memory_refs').each { |ref| raise "Memoria assente #{ref}" unless File.file?(ref) }
end
puts "OK: #{files.size} file YAML, #{stages.size} fasi e riferimenti locali"
