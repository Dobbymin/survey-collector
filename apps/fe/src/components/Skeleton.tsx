import { skeleton } from '@seed-design/css/recipes/skeleton'
import type { ReactNode } from 'react'
import { rowSlots } from './design'

export function SkeletonBlock({ width = '100%', height = '16px', className = '', radius = '8' }: {
  width?: string; height?: string; className?: string; radius?: '0' | '8' | '16' | 'full'
}) {
  return <span aria-hidden="true" className={skeleton({ radius, tone: 'neutral' }) + ' survey-skeleton-block ' + className}
    style={{ width, height }} />
}

export function SkeletonStatus({ message, children, className = '' }: { message: string; children: ReactNode; className?: string }) {
  return <div role="status" aria-live="polite" aria-busy="true" data-loading-skeleton className={className}>
    <span className="sr-only">{message}</span>
    <div aria-hidden="true">{children}</div>
  </div>
}

export function PendingLabel({ pending, label, waiting }: { pending: boolean; label: string; waiting: string }) {
  if (!pending) return <>{label}</>
  return <span className="survey-pending-label" data-loading-skeleton>
    <span aria-hidden="true" className="invisible">{label}</span>
    <span className="sr-only" role="status">{waiting}</span>
    <SkeletonBlock width="100%" height="12px" className="survey-pending-bar" />
  </span>
}

export function RefreshSkeleton({ message }: { message: string }) {
  return <div className="survey-refresh-indicator" role="status" data-loading-skeleton aria-busy="true">
    <span className="sr-only">{message}</span>
    <SkeletonBlock width="76px" height="12px" />
  </div>
}

export function SkeletonLines({ rows = 3, className = '' }: { rows?: number; className?: string }) {
  return <div className={'survey-skeleton-lines ' + className}>
    {Array.from({ length: rows }, (_, idx) => <SkeletonBlock key={idx} width={idx === rows - 1 ? '64%' : '100%'} height="12px" />)}
  </div>
}

export function SurveyRowSkeleton() {
  return <div aria-hidden="true" className={rowSlots.root + ' survey-row survey-row-skeleton'} data-loading-skeleton>
    <div className={rowSlots.content + ' min-w-0'}>
      <SkeletonBlock width="min(90%, 240px)" height="16px" className="survey-reward-skeleton" />
      <SkeletonBlock width="min(78%, 210px)" height="14px" />
      <div className="flex gap-1.5 items-center">
        <SkeletonBlock width="29px" height="12px" />
        <SkeletonBlock width="min(70%, 140px)" height="12px" />
      </div>
    </div>
    <div className="survey-deadline flex flex-col items-end gap-1">
      <SkeletonBlock width="42px" height="17px" />
      <SkeletonBlock width="82px" height="13px" />
    </div>
    <div className="survey-row-actions flex flex-wrap items-center justify-end gap-2">
      <SkeletonBlock width="var(--survey-compact-action-width)" height="var(--survey-compact-action-height)" />
      <SkeletonBlock width="var(--survey-compact-action-width)" height="var(--survey-compact-action-height)" />
    </div>
  </div>
}

export function SurveyListSkeleton({ rows = 8, message = '설문을 불러오는 중이에요.' }: { rows?: number; message?: string }) {
  return <SkeletonStatus message={message} className="survey-list">
    {Array.from({ length: Math.max(1, rows) }, (_, idx) => <SurveyRowSkeleton key={idx} />)}
  </SkeletonStatus>
}

export function AgentInstructionsSkeleton() {
  return <SkeletonStatus message="요청문을 불러오는 중이에요.">
    <div className="survey-agent-preview"><SkeletonLines /></div>
    <div className="survey-agent-actions flex flex-wrap gap-2">
      <SkeletonBlock width="98px" height="var(--survey-action-height)" />
      <SkeletonBlock width="86px" height="var(--survey-action-height)" />
    </div>
  </SkeletonStatus>
}

export function SurveyDetailSkeleton() {
  return <SkeletonStatus message="설문 상세 정보를 불러오는 중이에요.">
    <div className="space-y-4">
      <div className="survey-surface p-4 md:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <SkeletonBlock width="min(72%, 310px)" height="var(--seed-line-height-t11)" />
          <div className="flex gap-2"><SkeletonBlock width="50px" height="24px" /><SkeletonBlock width="60px" height="24px" /></div>
        </div>
        <SkeletonLines rows={2} />
        <div className="space-y-1">
          <div className="flex gap-2"><SkeletonBlock width="64px" height="14px" /><SkeletonBlock width="108px" height="14px" /></div>
          <div className="flex gap-2"><SkeletonBlock width="64px" height="14px" /><SkeletonBlock width="108px" height="14px" /></div>
        </div>
        <div className="flex flex-wrap gap-2">
          <SkeletonBlock width="124px" height="var(--survey-action-height)" />
          <SkeletonBlock width="104px" height="var(--survey-action-height)" />
          <SkeletonBlock width="94px" height="var(--survey-action-height)" />
        </div>
      </div>
      <div className="survey-surface p-4 md:p-6 space-y-2">
        <SkeletonBlock width="100px" height="var(--seed-line-height-t6)" />
        <SkeletonBlock width="min(88%, 400px)" height="var(--seed-line-height-t3)" />
        <div className="mt-4 divide-y divide-[var(--border-subtle)]">
          {Array.from({length:9}, (_, idx)=><div key={idx} className="flex items-center gap-3 py-2">
            <SkeletonBlock width="112px" height="var(--seed-line-height-t3)" />
            <SkeletonBlock width="min(42%, 130px)" height="var(--seed-line-height-t4)" />
          </div>)}
        </div>
      </div>
      <div className="survey-surface p-4 md:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <SkeletonBlock width="96px" height="var(--seed-line-height-t6)" />
          <SkeletonBlock width="208px" height="var(--survey-action-height)" />
        </div>
        <SkeletonBlock width="85%" height="14px" className="mt-3" />
      </div>
    </div>
  </SkeletonStatus>
}

export function AdminListSkeleton({ rows = 8 }: { rows?: number }) {
  return <SkeletonStatus message="운영자 설문 목록을 불러오는 중이에요." className="survey-surface">
    {Array.from({length: Math.max(1, rows)}, (_, idx)=><div key={idx} className={rowSlots.root + ' admin-list-row survey-admin-row-skeleton'}>
      <SkeletonBlock width="min(65%, 280px)" height="17px" />
      <SkeletonBlock width="90px" height="14px" />
    </div>)}
  </SkeletonStatus>
}

export function AdminDetailSkeleton() {
  return <SkeletonStatus message="설문 상세 정보를 불러오는 중이에요.">
    <article className="survey-surface p-4 space-y-3">
      <SkeletonBlock width="min(75%, 310px)" height="24px" />
      <SkeletonBlock width="min(90%, 400px)" height="19px" />
      <SkeletonLines rows={2} />
      <SkeletonBlock width="144px" height="18px" />
      <div className="survey-surface p-4 md:p-6 space-y-3">
        <div className="flex justify-between items-center gap-2"><SkeletonBlock width="min(45%, 175px)" height="24px" /><SkeletonBlock width="110px" height="var(--survey-action-height)" /></div>
        <SkeletonLines rows={3} />
        <SkeletonBlock width="80%" height="14px" />
      </div>
      <SkeletonBlock width="100px" height="var(--survey-action-height)" />
    </article>
  </SkeletonStatus>
}


export function HistoryRouteSkeleton() {
  return <section className="space-y-4"><h1 className="survey-page-title">내 참여 기록</h1><SkeletonStatus message="내 참여 기록을 불러오는 중이에요."><SkeletonBlock width="88%" height="19px" /><div className="survey-history-list mt-4"><SurveyRowSkeleton /><SurveyRowSkeleton /></div></SkeletonStatus></section>
}

export function AdminRouteSkeleton() {
  return <section className="mx-auto max-w-md space-y-4"><h1 className="survey-page-title">운영자 로그인</h1><SkeletonStatus message="운영자 화면을 불러오는 중이에요." className="survey-surface p-4"><div className="space-y-3"><SkeletonBlock width="60px" height="19px" /><SkeletonBlock height="var(--survey-action-height)" /><SkeletonBlock width="60px" height="19px" /><SkeletonBlock height="var(--survey-action-height)" /><SkeletonBlock height="var(--survey-action-height)" /></div></SkeletonStatus></section>
}
