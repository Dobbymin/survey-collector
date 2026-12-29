import { useEffect, useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { authenticateAdmin, clearAdminAuthorization, fetchAdminSurvey, fetchAdminSurveys } from '../api/admin'
import { useDeleteSurvey } from '../hooks/useParticipation'
import { useUiStore } from '../stores/uiStore'
import { CollectModal } from '../features/collect/CollectModal'
import { InstructionPanel } from '../features/participation/InstructionPanel'
import { QueryError } from '../components/QueryState'

const button = 'min-h-11 rounded-lg border border-[var(--border-strong)] bg-white px-3 py-2 text-sm cursor-pointer hover:bg-[var(--surface-hover)] disabled:opacity-50'
export function AdminPage() {
  const [authenticated, setAuthenticated] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<number | null>(null)
  const queryClient = useQueryClient()
  const openCollect = useUiStore(state => state.openCollectModal)
  const closeCollect = useUiStore(state => state.closeCollectModal)
  const list = useQuery({queryKey: ['admin-surveys', search, page], queryFn: () => fetchAdminSurveys(search, page), enabled: authenticated, retry: false})
  const detail = useQuery({queryKey: ['admin-survey', selected], queryFn: () => fetchAdminSurvey(selected!), enabled: authenticated && selected != null, retry: false})
  const deletion = useDeleteSurvey()
  useEffect(() => () => { clearAdminAuthorization(); closeCollect(); queryClient.removeQueries({queryKey:['admin-surveys']}); queryClient.removeQueries({queryKey:['admin-survey']}) }, [queryClient, closeCollect])
  async function login(e: FormEvent) {
    e.preventDefault(); if (pending) return
    setPending(true); setError('')
    try { await authenticateAdmin(username, password); setAuthenticated(true) }
    catch (err) { setError((err as Error).message) }
    finally { setPassword(''); setPending(false) }
  }
  function logout() {
    clearAdminAuthorization(); closeCollect(); setAuthenticated(false); setSelected(null)
    queryClient.removeQueries({queryKey:['admin-surveys']}); queryClient.removeQueries({queryKey:['admin-survey']})
  }
  if (!authenticated) return <section className="max-w-md space-y-4">
    <h1 className="text-xl font-bold">운영자 로그인</h1>
    <form onSubmit={login} className="space-y-3 rounded-xl border bg-white p-4">
      <label className="block text-sm">아이디<input className="block w-full rounded border p-2" autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} required /></label>
      <label className="block text-sm">비밀번호<input type="password" className="block w-full rounded border p-2" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required /></label>
      {error && <p role="alert" className="text-red-700 text-sm">{error}</p>}
      <button className={button} disabled={pending}>{pending ? '확인 중' : '로그인'}</button>
    </form>
  </section>
  return <section className="space-y-4">
    <div className="flex flex-wrap justify-between gap-2"><h1 className="text-xl font-bold">운영자 설문 관리</h1><div className="flex gap-2"><button type="button" className={button} onClick={openCollect}>설문 수집</button><button type="button" className={button} onClick={logout}>로그아웃</button></div></div>
    {selected === null ? <>
    <label htmlFor="admin-search" className="block text-sm font-medium">운영자 설문 검색</label>
    <input id="admin-search" aria-label="운영자 설문 검색" className="w-full rounded border bg-white p-2" placeholder="제목 또는 원문 검색" value={search} onChange={e=>{setSearch(e.target.value);setPage(1)}} />
    {list.isPending && <p role="status">불러오는 중이에요.</p>}
    {list.isError && <QueryError message="목록을 불러오지 못했어요." detail={list.error.message} onRetry={()=>void list.refetch()} />}
    {list.data && <div className="divide-y rounded-lg border bg-white">{list.data.items.map(row=><button key={row.id} type="button" onClick={()=>setSelected(row.id)}  className="block w-full p-3 text-left break-words hover:bg-[var(--surface-hover)]">{row.title || '제목 없는 설문'} <span className="text-xs text-[var(--text-muted)]">{row.deadline || '마감 미정'}</span></button>)}{!list.data.items.length && <p className="p-3">설문이 없어요.</p>}</div>}
    <div className="flex gap-2"><button className={button} disabled={page===1} onClick={()=>setPage(page-1)}>이전</button><span>{page} 페이지</span><button className={button} disabled={!list.data || page*list.data.limit>=list.data.total} onClick={()=>setPage(page+1)}>다음</button></div>
    </> : <button type="button" className={button} onClick={()=>setSelected(null)}>목록으로</button>}
    {selected!=null && detail.isPending && <p role="status">상세 확인 중이에요.</p>}
    {detail.isError && <QueryError message="상세를 열지 못했어요." detail={detail.error.message} onRetry={()=>void detail.refetch()} />}
    {selected!=null && detail.data && <article className="space-y-3 rounded-lg border bg-white p-4">
      <h2 className="text-lg font-semibold break-words">{detail.data.title}</h2>
      <p className="text-sm">이전 기록: {detail.data.participation_status} / {detail.data.participation_completed_at || '완료 시각 없음'}</p>
      <p className="whitespace-pre-wrap break-words text-sm">{detail.data.participation_notes}</p>
      <details><summary className="cursor-pointer">원문 및 기존 기록</summary><p className="whitespace-pre-wrap break-words text-sm">{detail.data.source_text}</p><p className="text-sm">시작 시각: {detail.data.participation_started_at ?? '없음'}</p></details>
      <InstructionPanel key={detail.data.id} survey={detail.data}/>
      <button className={button} type="button" disabled={deletion.isPending} onClick={()=>{if(window.confirm('이 설문을 삭제할까요?')) deletion.mutate(detail.data.id,{onSuccess:()=>setSelected(null)})}}>설문 삭제</button>
      {deletion.isError && <p role="alert" className="text-sm text-red-700">{deletion.error.message}</p>}
    </article>}
    <CollectModal />
  </section>
}
