# frozen_string_literal: true

# Review packets are synthetic evidence, never authority to publish.
module Review
  def validate_packet(item)
    check(item.is_a?(Hash), 'review')
    %w[base candidate criteria artifacts review_type].each { |k| check(present?(item[k]), k) }
    check(@reviews.empty? || item['criteria'] == @reviews.first['criteria'], 'criteria')
    check(item['base'] == @q['revision'], 'base')
    check(!@reviews.any? { |r| r['candidate'] == item['candidate'] }, 'duplicate candidate')
    case item['review_type']
    when 'same_session'
      # Default procedural review, with no claim of independence.
    when 'independent'
      att = item['attestation']
      check(att.is_a?(Hash) && att['reviewer'] == 'separate' && present?(att['proof']) &&
            att['candidate'] == item['candidate'], 'independent evidence')
    else
      check(false, 'review_type')
    end
  end

  def baseline_failure(item)
    tests = item['tests']
    return 'missing tests' unless tests.is_a?(Array) && tests.any? && tests.all? { |t| present?(t) }
    return 'missing regression' if @reviews.any? && (tests - @reviews.flat_map { |r| Array(r['tests']) }).empty?
    return 'missing evidence' unless present?(item['evidence'])
    return 'baseline failed' unless item['suite'] == 'passed'
  end

  def inspect_candidate(item)
    validate_packet(item)
    packet = item.slice('base', 'candidate', 'criteria', 'artifacts', 'tests', 'evidence',
                        'review_type', 'attestation', 'finding').merge('objective' => @q['objective'])
    # Rebuild earlier blocked segments without repeating a task or consuming fresh calls.
    while (old = @prior[@runs.size]) && old['stage'] == 'baseline' && old['output'] == 'blocked'
      step('baseline', item['candidate'], 'blocked')
      step('handoff', @prior.fetch(@runs.size)['input'], 'blocked')
    end
    if present?(item['unavailable'])
      step('baseline', item['candidate'], 'blocked')
      @reviews << packet.merge('baseline' => 'blocked')
      step('handoff', item['unavailable'], 'blocked')
      finish('blocked', 'baseline', item['unavailable'], 'reviewer')
    end
    reason = baseline_failure(item)
    packet['baseline'] = reason ? 'failed' : 'passed'
    step('baseline', item['candidate'], packet['baseline'])
    @reviews << packet
    return reason if reason

    if item.key?('finding')
      finding = item['finding']
      %w[reference impact steps expected observed fix].each do |field|
        check(finding.is_a?(Hash) && present?(finding[field]), "finding #{field}")
      end
      reason = finding['fix']
    elsif !present?(item['verification_proof'])
      reason = 'missing verification'
    else
      packet['verification_proof'] = item['verification_proof']
    end
    packet['verification'] = reason ? 'failed' : 'passed'
    step('verify', item['candidate'], packet['verification'])
    reason
  end

  def develop
    proposals = @q.fetch('reviews', [])
    check(proposals.is_a?(Array), 'reviews')
    step('implement', @q['objective'], 'diff and tests')
    finish('waiting', 'baseline') if proposals.empty?
    proposals.each_with_index do |item, i|
      reason = inspect_candidate(item)
      unless reason
        step('handoff', item['candidate'], 'synthetic review only')
        finish('passed')
      end
      if @corrections >= policy['corrections']
        finish('blocked', 'implement', 'correction limit')
      end
      finish('failed', 'implement', reason, 'task-worker') unless proposals[i + 1]
      @corrections += 1
      step('implement', reason, 'regression and fix')
    end
  end
end
