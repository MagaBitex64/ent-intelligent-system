'use client'

import Link from 'next/link'
import { FormEvent, useState } from 'react'
import useSWR from 'swr'
import { ArrowLeft, BookOpenCheck, Clock3 } from 'lucide-react'

import { api, fetcher } from '@/lib/api'
import { Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from '@/components/ui'

type Topic = { code: string; label: string; order: number }
type Followup = {
  id: number
  question_count: number
  correct_count: number
  unseen_questions: boolean
  recorded_on: string
}
type StudySession = {
  id: number
  subject: 'mathematics' | 'informatics'
  topic_code: string
  method: string
  active_minutes: number
  studied_on: string
  material: string
  followups: Followup[]
}
type StudyData = {
  summary: { session_count: number; active_minutes: number }
  sessions: StudySession[]
  methods: { code: string; label: string }[]
  taxonomy: Record<string, Topic[]>
}

const SUBJECTS = [
  { code: 'mathematics', label: 'Математика' },
  { code: 'informatics', label: 'Информатика' },
] as const

function localToday() {
  const date = new Date()
  const offset = date.getTimezoneOffset()
  return new Date(date.getTime() - offset * 60_000).toISOString().slice(0, 10)
}

export default function EntStudyLogPage() {
  const { data, error, isLoading, mutate } = useSWR<StudyData>('/ent-trial/my-study-sessions', fetcher)
  const [subject, setSubject] = useState<'mathematics' | 'informatics'>('mathematics')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [followupFor, setFollowupFor] = useState<number | null>(null)

  async function saveSession(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || !data) return
    const form = event.currentTarget
    const values = new FormData(form)
    setBusy(true)
    setMessage('')
    try {
      await api('/ent-trial/my-study-sessions', { method: 'POST', body: {
        subject,
        topic_code: String(values.get('topic_code') || ''),
        method: String(values.get('method') || ''),
        active_minutes: Number(values.get('active_minutes')),
        studied_on: String(values.get('studied_on') || ''),
        material: String(values.get('material') || ''),
      } })
      form.reset()
      setMessage('Занятие записано.')
      await mutate()
    } catch (cause) {
      setMessage((cause as Error).message || 'Не удалось сохранить занятие.')
    } finally {
      setBusy(false)
    }
  }

  async function saveFollowup(event: FormEvent<HTMLFormElement>, sessionId: number) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const values = new FormData(form)
    setBusy(true)
    setMessage('')
    try {
      await api(`/ent-trial/my-study-sessions/${sessionId}/follow-ups`, { method: 'POST', body: {
        question_count: Number(values.get('question_count')),
        correct_count: Number(values.get('correct_count')),
        unseen_questions: values.get('unseen_questions') === 'on',
        recorded_on: String(values.get('recorded_on') || ''),
      } })
      form.reset()
      setFollowupFor(null)
      setMessage('Результат проверки записан.')
      await mutate()
    } catch (cause) {
      setMessage((cause as Error).message || 'Не удалось сохранить результат.')
    } finally {
      setBusy(false)
    }
  }

  if (isLoading) return <Spinner className="mt-20" />

  return <div className="mx-auto max-w-5xl space-y-6">
    <PageHeader
      eyebrow="ПОДГОТОВКА К ЕНТ · МАТЕМАТИКА И ИНФОРМАТИКА"
      title="Журнал подготовки"
      description="Записывайте активное время занятий и проверяйте результат на новых заданиях."
      actions={<Button asChild variant="secondary"><Link href="/ent-trial/analytics"><ArrowLeft size={16} />К аналитике</Link></Button>}
    />

    {error ? <ErrorState message={error.message || 'Не удалось загрузить журнал.'} /> : data && <>
      <Card className="flex flex-wrap gap-x-8 gap-y-3 p-5">
        <p className="flex items-center gap-2 text-sm"><BookOpenCheck size={17} />Занятий записано: <strong>{data.summary.session_count}</strong></p>
        <p className="flex items-center gap-2 text-sm"><Clock3 size={17} />Активное время всего: <strong>{data.summary.active_minutes} мин</strong></p>
      </Card>

      <Card className="p-5 sm:p-6">
        <h2 className="mb-4 text-lg font-bold">Записать занятие</h2>
        <form onSubmit={saveSession} className="grid gap-4 sm:grid-cols-2">
          <label className="block space-y-1 text-sm"><span>Предмет</span><select className="w-full rounded-xl border border-border bg-surface p-3" value={subject} onChange={event => setSubject(event.target.value as typeof subject)}>{SUBJECTS.map(item => <option key={item.code} value={item.code}>{item.label}</option>)}</select></label>
          <label className="block space-y-1 text-sm"><span>Тема</span><select required name="topic_code" className="w-full rounded-xl border border-border bg-surface p-3"><option value="">Выберите тему</option>{(data.taxonomy[subject] ?? []).map(topic => <option key={topic.code} value={topic.code}>{topic.label}</option>)}</select></label>
          <label className="block space-y-1 text-sm"><span>Метод подготовки</span><select required name="method" className="w-full rounded-xl border border-border bg-surface p-3"><option value="">Выберите метод</option>{data.methods.map(method => <option key={method.code} value={method.code}>{method.label}</option>)}</select></label>
          <label className="block space-y-1 text-sm"><span>Активные минуты</span><input required name="active_minutes" type="number" min="1" max="600" className="w-full rounded-xl border border-border bg-surface p-3" placeholder="Например, 45" /></label>
          <label className="block space-y-1 text-sm"><span>Дата занятия</span><input required name="studied_on" type="date" max={localToday()} defaultValue={localToday()} className="w-full rounded-xl border border-border bg-surface p-3" /></label>
          <label className="block space-y-1 text-sm sm:col-span-2"><span>Материал или заметка (необязательно)</span><input name="material" maxLength={300} className="w-full rounded-xl border border-border bg-surface p-3" placeholder="Например, вариант задач по тригонометрии" /></label>
          <div className="sm:col-span-2"><Button type="submit" disabled={busy}>{busy ? 'Сохраняю…' : 'Сохранить занятие'}</Button></div>
        </form>
        {message && <p role="status" className="mt-3 text-sm text-muted">{message}</p>}
      </Card>

      <section className="space-y-3">
        <h2 className="text-lg font-bold">Недавние занятия</h2>
        {!data.sessions.length ? <EmptyState icon={<BookOpenCheck size={28} />} title="Записей пока нет" hint="Добавьте занятие — позже можно будет сравнивать методы подготовки и результаты по темам." /> : data.sessions.map(session => {
          const topic = data.taxonomy[session.subject]?.find(item => item.code === session.topic_code)
          const method = data.methods.find(item => item.code === session.method)?.label ?? session.method
          return <Card key={session.id} className="space-y-4 p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div><h3 className="font-semibold">{SUBJECTS.find(item => item.code === session.subject)?.label} · {topic?.label ?? session.topic_code}</h3><p className="mt-1 text-sm text-muted">{session.studied_on} · {session.active_minutes} мин · {method}</p>{session.material && <p className="mt-2 text-sm">{session.material}</p>}</div>
              <Button size="sm" variant="secondary" onClick={() => setFollowupFor(followupFor === session.id ? null : session.id)}>Добавить проверку</Button>
            </div>
            {session.followups.length > 0 && <div className="space-y-2 border-t border-border pt-3"><p className="text-sm font-medium">Последующие проверки</p>{session.followups.map(followup => <p key={followup.id} className="text-sm text-muted">{followup.recorded_on}: {followup.correct_count} / {followup.question_count} правильных ({Math.round(followup.correct_count / followup.question_count * 100)}%){followup.unseen_questions ? ' · новые задания' : ' · задания могли встречаться раньше'}</p>)}</div>}
            {followupFor === session.id && <form onSubmit={event => void saveFollowup(event, session.id)} className="grid gap-3 border-t border-border pt-4 sm:grid-cols-2">
              <label className="block space-y-1 text-sm"><span>Всего заданий</span><input required name="question_count" type="number" min="1" max="300" className="w-full rounded-xl border border-border bg-surface p-3" /></label>
              <label className="block space-y-1 text-sm"><span>Правильных ответов</span><input required name="correct_count" type="number" min="0" max="300" className="w-full rounded-xl border border-border bg-surface p-3" /></label>
              <label className="block space-y-1 text-sm"><span>Дата проверки</span><input required name="recorded_on" type="date" min={session.studied_on} max={localToday()} defaultValue={localToday() < session.studied_on ? session.studied_on : localToday()} className="w-full rounded-xl border border-border bg-surface p-3" /></label>
              <label className="flex items-center gap-2 self-end pb-3 text-sm"><input name="unseen_questions" type="checkbox" />Задания новые / ранее не решались</label>
              <div className="sm:col-span-2"><Button type="submit" size="sm" disabled={busy}>{busy ? 'Сохраняю…' : 'Сохранить проверку'}</Button></div>
            </form>}
          </Card>
        })}
        {data.sessions.length === 100 && <p className="text-sm text-muted">Показаны последние 100 занятий. Итоговое время в сводке учитывает все записи.</p>}
      </section>
      <p className="text-xs text-muted">Записи вводит сам ученик. Они помогают анализировать подготовку, но сами по себе не доказывают, что конкретный метод вызвал рост балла.</p>
    </>}
  </div>
}
