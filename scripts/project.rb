# frozen_string_literal: true

require 'yaml'
require 'pathname'
require 'open3'
require 'tsort'
require_relative 'contracts'
include Contracts

FACTORY = Pathname.new(__dir__).parent.realpath
TEMPLATE = FACTORY / 'templates/project'

def document(path)
  abort "File assente o collegamento simbolico: #{path}" unless path.file? && !path.symlink?
  value = read_yaml(path.to_s)
  abort "Attesa una mappa YAML in #{path}" unless value.is_a?(Hash)
  value
end

def required_text(record, *keys)
  keys.each do |key|
    value = record[key]
    abort "Testo mancante: #{key}" unless value.is_a?(String) && !value.strip.empty?
  end
end

def items(record, key, empty: false)
  list = record[key]
  abort "Lista non valida: #{key}" unless list.is_a?(Array) && (empty || !list.empty?)
  list
end

def texts(record, key, empty: false)
  items(record, key, empty: empty).each do |value|
    abort "Voce vuota in #{key}" unless value.is_a?(String) && !value.strip.empty?
  end
end

def index_by_id(plan, key)
  items(plan, key).each_with_object({}) do |row, result|
    required_text(row, 'id', 'title')
    id = row['id']
    abort "ID non valido o duplicato: #{id}" unless id.match?(/\A[A-Za-z0-9][A-Za-z0-9_-]*\z/) && !result.key?(id)
    result[id] = row
  end
end

def check_variant(profile)
  check_gates((FACTORY / 'workflow/gates.yaml').to_s)
  abort 'project.yaml: version non supportata' unless profile['version'] == 1
  extra = profile.keys - %w[version id destination repository board blueprint]
  abort "project.yaml: campi non ammessi #{extra}" unless extra.empty?
  variant = profile['blueprint']
  abort 'project.yaml: blueprint assente' unless variant.is_a?(Hash)
  extra = variant.keys - %w[rationale research_questions architecture_checks verification_checks required_gates]
  abort "project.yaml: override non ammessi #{extra}" unless extra.empty?
  # Older v1 profiles inherit the same gates. An explicit list is an assertion, never an override.
  required = variant.fetch('required_gates', GATES.keys)
  unless required.is_a?(Array) && required.all? { |id| id.is_a?(String) } && required.sort == GATES.keys.sort
    abort "project.yaml: required_gates #{required.inspect}, attesi #{GATES.keys}"
  end
  required_text(variant, 'rationale')
  texts(variant, 'research_questions', empty: true)
  texts(variant, 'architecture_checks')
  texts(variant, 'verification_checks')
end

def check_plan(dir, delivered)
  profile = document(dir / 'project.yaml')
  required_text(profile, 'id', 'destination')
  abort 'ID progetto non valido' unless profile['id'].match?(/\A[a-zA-Z0-9][a-zA-Z0-9_-]*\z/)
  abort 'Destinazione non valida' unless %w[local github-private].include?(profile['destination'])
  check_variant(profile)
  brief = document(dir / 'brief.yaml')
  required_text(brief, 'audience', 'problem', 'first_scenario')
  texts(brief, 'success_criteria')
  architecture = document(dir / 'architecture.yaml')
  items(architecture, 'components').each { |part| required_text(part, 'name', 'responsibility') }
  items(architecture, 'decisions').each { |decision| required_text(decision, 'choice', 'reason') }
  texts(architecture, 'data_flow')
  texts(architecture, 'review_evidence') if delivered
  plan = document(dir / 'backlog.yaml')
  milestones = index_by_id(plan, 'milestones')
  issues = index_by_id(plan, 'issues')
  statuses = document(FACTORY / 'workflow/github.yaml').fetch('project').fetch('status')
  milestones.each do |id, row|
    texts(row, 'exit_criteria')
    abort "Milestone senza issue: #{id}" unless issues.values.any? { |i| i['milestone'] == id }
  end
  issues.each do |id, row|
    abort "Milestone sconosciuta per #{id}" unless milestones.key?(row['milestone'])
    texts(row, 'acceptance')
    abort "Stato non valido per #{id}" unless statuses.include?(row['status'])
    abort "Impatto visivo mancante per #{id}" unless [true, false].include?(row['visual'])
    deps = items(row, 'depends_on', empty: true)
    abort "Dipendenza da sé stessa: #{id}" if deps.include?(id)
    abort "Dipendenze non valide per #{id}" unless (deps - issues.keys).empty? && deps.uniq == deps
  end
  TSort.tsort(issues.keys.method(:each), lambda { |id, &block| issues[id]['depends_on'].each(&block) })
  if profile['destination'] == 'github-private' && delivered
    required_text(profile, 'repository', 'board')
    repo = profile['repository']
    abort 'URL repository non valido' unless repo.match?(%r{\Ahttps://github\.com/[\w.-]+/[\w.-]+\z})
    abort 'URL board non valido' unless profile['board'].match?(%r{\Ahttps://github\.com/(users|orgs)/[\w.-]+/projects/\d+/?\z})
    { 'milestone' => milestones, 'issues' => issues }.each do |kind, rows|
      urls = rows.values.map { |row| row['url'] }
      pattern = %r{\A#{Regexp.escape(repo)}/#{kind}/[1-9]\d*\z}
      abort "URL #{kind} mancanti, duplicati o esterni" unless urls.uniq == urls && urls.all? { |u| pattern.match?(u.to_s) }
    end
  end
  puts "Piano locale valido: #{milestones.length} milestone, #{issues.length} issue"
end

action, target = ARGV
abort 'Uso: ruby scripts/project.rb init|check|delivery DIRECTORY_PRODOTTO' unless ARGV.length == 2 && %w[init check delivery].include?(action)
root = Pathname.new(target).realpath
git_root, status = Open3.capture2('git', '-C', root.to_s, 'rev-parse', '--show-toplevel')
abort 'Indica la radice della repository prodotto' unless status.success? && Pathname.new(git_root.chomp).realpath == root
abort 'Usa una repository esterna alla factory' if root == FACTORY || root.to_s.start_with?(FACTORY.to_s + '/')
dir = root / '.factory'
abort 'La cartella del piano è un collegamento simbolico' if dir.symlink?
if action == 'init'
  dir.mkdir unless dir.directory?
  TEMPLATE.glob('*.yaml').each do |source|
    dest = dir / source.basename
    abort "Collegamento simbolico: #{dest}" if dest.symlink?
    if dest.exist?
      puts "Conservato #{dest}"
    else
      dest.open('wx') { |file| file.write(source.read) }
      puts "Creato #{dest}"
    end
  end
else
  begin
    check_plan(dir, action == 'delivery')
  rescue TSort::Cyclic => error
    abort "Dipendenze cicliche: #{error.message}"
  end
end
