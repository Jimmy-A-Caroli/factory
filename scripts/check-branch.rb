# frozen_string_literal: true

require 'json'
require 'yaml'

policy = YAML.safe_load(File.read(File.join(__dir__, '../workflow/branching.yaml')))
pr = JSON.parse(File.read(ARGV.fetch(0))).fetch('pull_request')
head = pr.fetch('head')
base = pr.fetch('base')
source = head.fetch('ref')
target = base.fetch('ref')
route = "Branch #{source} → #{target}"

if target == policy.dig('release', 'target')
  unless source == policy.dig('release', 'source') && head.dig('repo', 'full_name') == base.dig('repo', 'full_name')
    abort "#{route}: solo dev della stessa repository può entrare in main"
  end
  evidence = ARGV[1]
  abort "#{route}: prova CI di dev assente" unless evidence && File.file?(evidence)
  runs = JSON.parse(File.read(evidence)).fetch('workflow_runs')
  latest = runs.select do |run|
    run['event'] == 'push' && run['head_branch'] == source && run['head_sha'] == head.fetch('sha')
  end.max_by { |run| run.fetch('run_number') }
  unless latest && latest['status'] == 'completed' && latest['conclusion'] == 'success'
    abort "#{route}: Baseline di dev non verde per #{head['sha']}"
  end
elsif target == policy.dig('integration', 'branch')
  issues = [pr['title'], pr['body']].join("\n").scan(/(?<![\w\/])#([1-9]\d*)\b/).flatten
  if source == policy.dig('bugfix', 'branch')
    abort "#{route}: BUGFIX deve appartenere a questa repository" unless head.dig('repo', 'full_name') == base.dig('repo', 'full_name')
    abort "#{route}: manca il riferimento alla issue" if issues.empty?
    revisions = [base['sha'], head['sha']]
    unless revisions.all? { |sha| sha.to_s.match?(/\A[0-9a-f]{40}\z/) } &&
           system('git', 'merge-base', '--is-ancestor', *revisions)
      abort "#{route}: allineare BUGFIX alla revisione corrente di dev"
    end
  else
    match = Regexp.new(policy.dig('feature', 'pattern')).match(source)
    abort "#{route}: usare nome-feature-numero" unless match
    abort "#{route}: manca il riferimento ##{match[1]} nella PR" unless issues.include?(match[1])
  end
else
  abort "#{route}: destinazione non prevista"
end
puts "#{route}: OK"
