import type { Survey } from '../../types/api'

// 1=필요, 0=불필요, null=미확인
function triLabel(value: number | null, positive: string, negative: string): string {
  if (value === 1) return positive
  if (value === 0) return negative
  return '미확인'
}

function triClass(value: number | null): string {
  if (value === 1) return 'font-medium text-amber-700'
  return 'text-[var(--text-primary)]'
}

export function ParticipationConditions({ survey }: { survey: Survey }) {
  const rows: { label: string; value: string; className?: string }[] = [
    {
      label: '로그인',
      value: triLabel(survey.requires_login, '필요', '불필요'),
      className: triClass(survey.requires_login),
    },
    {
      label: 'SNS 게시',
      value: triLabel(survey.requires_sns_post, '필요', '불필요'),
      className: triClass(survey.requires_sns_post),
    },
    {
      label: 'SNS 게시 조건',
      value: survey.sns_post_details || '미확인',
    },
    {
      label: '참여 대상·자격',
      value: survey.eligibility || '미확인',
    },
    {
      label: '개인정보 제공',
      value: triLabel(survey.personal_data_required, '요구됨', '불필요'),
      className: triClass(survey.personal_data_required),
    },
    {
      label: '참여 보상',
      value: survey.reward || '미확인',
    },
  ]

  return (
    <section className="rounded-md border border-[var(--border-subtle)] bg-[var(--surface-primary)] p-4 md:p-6">
      <h2 className="text-sm font-semibold text-[var(--text-primary)]">참여 조건</h2>
      <p className="mt-1 text-xs text-[var(--text-muted)]">
        미확인 항목은 수집 시점에 판단되지 않은 것입니다. 진행 전에 확인하세요.
      </p>
      <dl className="mt-4 divide-y divide-[var(--border-subtle)] border-t border-[var(--border-subtle)] text-sm">
        {rows.map((row) => (
          <div key={row.label} className="flex gap-3 py-2">
            <dt className="w-28 shrink-0 text-xs font-medium text-[var(--text-muted)]">
              {row.label}
            </dt>
            <dd className={row.className ?? 'text-[var(--text-primary)]'}>{row.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
