require 'yaml'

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

files = Dir.glob('{*.yaml,*.yml,workflow/*.yaml,memory/**/*.yaml,.github/ISSUE_TEMPLATE/*.yml}')
files.each { |path| read_yaml(path) }
factory = read_yaml('factory.yaml')
raise 'Versione inattesa' unless factory.fetch('schemaVersion') == '0.2.0'
graph = factory.fetch('blueprint')
stages = graph.fetch('stages')
entry = graph.fetch('start').fetch('to')
raise 'Ingresso assente' unless stages.key?(entry)
raise 'Worker radice assente' unless File.file?("workers/#{graph.fetch('worker')}/worker.md")
edges = {}
stages.each do |name, stage|
  raise "Prompt assente: #{name}" unless stage['prompt']
  raise "Worker assente: #{name}" unless File.file?("workers/#{stage.fetch('worker')}/worker.md")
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
read_yaml('workflow/gates.yaml').fetch('gates').each do |gate|
  raise "Fase gate sconosciuta #{gate['id']}" unless stages.key?(gate.fetch('stage'))
end
read_yaml('workflow/tasks.yaml').fetch('tasks').each do |task|
  raise 'Fase task sconosciuta' unless stages.key?(task.fetch('stage'))
  task.fetch('memory_refs').each { |ref| raise "Memoria assente #{ref}" unless File.file?(ref) }
end
puts "OK: #{files.size} file YAML, #{stages.size} fasi e riferimenti locali"
