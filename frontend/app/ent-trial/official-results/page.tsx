'use client'

import Link from 'next/link'
import { FormEvent, useState } from 'react'
import useSWR from 'swr'
import { ArrowLeft, Award, ShieldCheck, Trash2 } from 'lucide-react'

import { api, fetcher } from '@/lib/api'
import { Button, Card, EmptyState, ErrorState, PageHeader, Spinner } from '@/components/ui'

type ConsentSettings = {
  ready: boolean
  consent_ready: boolean
  pseudonymization_ready: boolean
  operator_name: string
  operator_bin: string
  consent_valid_until: string
  data_location: string
  third_parties: string
  cross_border: string
  consent_version: string
}
type ResultRecord = {
  id: number
  sitting_date: string
  mathematics_score: number
  informatics_score: number
  source: 'student_reported'
}
type ConsentRecord = {
  consent_version: string
  collection_confirmed: boolean
  collection_withdrawn_at: string | null
  research_opt_in: boolean
  research_withdrawn_at: string | null
  consented_at: string
  terms_snapshot: Record<string, unknown>
}
type OfficialData = { consent_settings: ConsentSettings; data_subject_name: string; consent: ConsentRecord | null; results: ResultRecord[] }

function localToday() {
  const date = new Date()
  const offset = date.getTimezoneOffset()
  return new Date(date.getTime() - offset * 60_000).toISOString().slice(0, 10)
}

export default function OfficialResultsPage() {
  const { data, error, isLoading, mutate } = useSWR<OfficialData>('/ent-trial/my-official-results', fetcher)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [actingAs, setActingAs] = useState<'student' | 'legal_representative'>('student')

  async function acceptConsent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const values = new FormData(form)
    setBusy(true); setMessage('')
    try {
      await api('/ent-trial/my-research-consent', { method: 'POST', body: {
        collection_confirmed: values.get('collection_confirmed') === 'on',
        research_opt_in: values.get('research_opt_in') === 'on',
        acting_as: actingAs,
        representative_name: String(values.get('representative_name') || ''),
      } })
      setMessage('Согласие записано. Теперь можно добавить официальный результат.')
      await mutate()
    } catch (cause) { setMessage((cause as Error).message || 'Не удалось сохранить согласие.') }
    finally { setBusy(false) }
  }

  async function saveResult(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const values = new FormData(form)
    setBusy(true); setMessage('')
    try {
      await api('/ent-trial/my-official-results', { method: 'POST', body: {
        sitting_date: String(values.get('sitting_date') || ''),
        mathematics_score: Number(values.get('mathematics_score')),
        informatics_score: Number(values.get('informatics_score')),
      } })
      form.reset()
      setMessage('Результат сохранён в вашем аккаунте.')
      await mutate()
    } catch (cause) { setMessage((cause as Error).message || 'Не удалось сохранить результат.') }
    finally { setBusy(false) }
  }

  async function withdrawResearch() {
    if (busy) return
    setBusy(true); setMessage('')
    try { await api('/ent-trial/my-research-consent/withdraw', { method: 'POST', body: {} }); setMessage('Согласие на дипломное исследование отозвано. Официальный результат останется в личной аналитике.'); await mutate() }
    catch (cause) { setMessage((cause as Error).message || 'Не удалось отозвать согласие.') }
    finally { setBusy(false) }
  }

  async function withdrawDataConsent() {
    if (busy || !window.confirm('Отозвать согласие на хранение и удалить все ваши официальные результаты из системы?')) return
    setBusy(true); setMessage('')
    try { await api('/ent-trial/my-official-results/withdraw-consent', { method: 'POST', body: {} }); setMessage('Согласие отозвано, официальные результаты удалены.'); await mutate() }
    catch (cause) { setMessage((cause as Error).message || 'Не удалось отозвать согласие.') }
    finally { setBusy(false) }
  }

  async function deleteResult(resultId: number) {
    if (busy || !window.confirm('Удалить этот официальный результат из вашего аккаунта?')) return
    setBusy(true); setMessage('')
    try { await api(`/ent-trial/my-official-results/${resultId}`, { method: 'DELETE' }); setMessage('Официальный результат удалён.'); await mutate() }
    catch (cause) { setMessage((cause as Error).message || 'Не удалось удалить результат.') }
    finally { setBusy(false) }
  }

  if (isLoading) return <Spinner className="mt-20" />
  const settings = data?.consent_settings
  const savedTerms = data?.consent?.terms_snapshot ?? {}
  const consentValidUntil = String(savedTerms.consent_valid_until || '')
  const currentConsentVersion = Boolean(data?.consent && settings && data.consent.consent_version === settings.consent_version)
  const activeConsent = Boolean(data?.consent?.collection_confirmed && !data.consent.collection_withdrawn_at && currentConsentVersion && consentValidUntil >= localToday())
  const researchActive = Boolean(data?.consent?.research_opt_in && !data?.consent?.research_withdrawn_at && currentConsentVersion && consentValidUntil >= localToday())

  return <div className="mx-auto max-w-4xl space-y-6">
    <PageHeader eyebrow="ДИПЛОМНАЯ СИСТЕМА · ЕНТ" title="Официальные результаты" description="Добавляйте собственные результаты по математике и информатике, чтобы позднее сопоставить их с историей подготовки." actions={<Button asChild variant="secondary"><Link href="/ent-trial/analytics"><ArrowLeft size={16} />К аналитике</Link></Button>} />
    {error ? <ErrorState message={error.message || 'Не удалось загрузить данные.'} /> : data && <>
      {!settings?.consent_ready && <Card className="border-warning/30 bg-warning/5 p-5"><h2 className="font-semibold">Сбор пока выключен</h2><p className="mt-2 text-sm text-muted">Перед записью баллов оператор должен заполнить в конфигурации системы свои реквизиты, место и срок хранения, сведения о получателях и трансграничной передаче. Пока этих подтверждённых условий нет, форма не отправляет результаты.</p></Card>}

      {settings?.consent_ready && (!activeConsent || !researchActive) && <Card className="space-y-4 p-5 sm:p-6">
        <div><h2 className="font-bold">{activeConsent ? 'Согласие на исследование' : 'Условия обработки данных'}</h2><p className="mt-1 text-sm text-muted">Ученик: {data.data_subject_name}<br />Оператор: {settings.operator_name} · БИН {settings.operator_bin}</p></div>
        <dl className="grid gap-3 rounded-xl bg-surface-muted p-4 text-sm sm:grid-cols-2"><div><dt className="text-muted">Срок согласия</dt><dd>до {settings.consent_valid_until}</dd></div><div><dt className="text-muted">Место хранения</dt><dd>{settings.data_location}</dd></div><div><dt className="text-muted">Получатели/третьи лица</dt><dd>{settings.third_parties}</dd></div><div><dt className="text-muted">Трансграничная передача</dt><dd>{settings.cross_border === 'yes' ? 'Да' : 'Нет'}</dd></div><div><dt className="text-muted">Публикация в открытых источниках</dt><dd>Нет</dd></div><div><dt className="text-muted">Версия условий</dt><dd>{settings.consent_version}</dd></div></dl>
        <div className="rounded-xl border border-border p-4 text-sm"><p className="font-medium">Будут собираться:</p><ul className="mt-2 list-disc space-y-1 pl-5 text-muted"><li>дата официального ЕНТ и баллы по математике и информатике;</li><li>предшествующие полные пробники: баллы, ответы, темы, формат, сложность и длительность;</li><li>зафиксированные периоды отсутствия во время пробника — только для оценки активной длительности пробника;</li><li>занятия и последующие проверки по этим предметам.</li></ul><p className="mt-3 text-muted">Результат вводите вы; он будет отмечен как самостоятельно сообщённый, а не подтверждённый НЦТ. Для исследования аккаунт заменяется ключевым псевдонимом; это псевдонимизация, а не полная анонимизация.</p></div>
        <form onSubmit={acceptConsent} className="space-y-4">
          <label className="block space-y-1 text-sm"><span>Кто даёт согласие</span><select className="w-full rounded-xl border border-border bg-surface p-3" value={actingAs} onChange={event => setActingAs(event.target.value as typeof actingAs)}><option value="student">Я — ученик и имею право дать согласие самостоятельно</option><option value="legal_representative">Я — законный представитель ученика</option></select></label>
          {actingAs === 'legal_representative' && <label className="block space-y-1 text-sm"><span>ФИО законного представителя</span><input required name="representative_name" maxLength={160} className="w-full rounded-xl border border-border bg-surface p-3" /></label>}
          <label className="flex items-start gap-3 text-sm"><input required name="collection_confirmed" type="checkbox" className="mt-1" /><span>Соглашаюсь на сбор и обработку перечисленных данных для хранения официального результата и показа личной аналитики. Подтверждаю, что действую от своего имени или как законный представитель ученика.</span></label>
          <label className="flex items-start gap-3 text-sm"><input name="research_opt_in" type="checkbox" disabled={!settings.ready} className="mt-1" /><span>Отдельно разрешаю использовать данные для дипломного исследования точности прогноза: в набор попадут профильные признаки и баллы с псевдонимом, без имени и email. Это необязательно; согласие можно отозвать, не удаляя результат из личной аналитики.{!settings.ready && ' Исследовательская выгрузка пока отключена до настройки секретного ключа.'}</span></label>
          <Button type="submit" disabled={busy}><ShieldCheck size={16} />{busy ? 'Сохраняю…' : 'Подтвердить условия'}</Button>
        </form>
      </Card>}

      {activeConsent && <>
        <Card className="space-y-3 p-5"><h2 className="font-bold">Добавить результат ЕНТ</h2><p className="text-sm text-muted">Запись хранится в вашем аккаунте и не видна другим ученикам. Дипломная выгрузка включает результат только при отдельном согласии.</p>
          <form onSubmit={saveResult} className="grid gap-4 sm:grid-cols-3"><label className="block space-y-1 text-sm"><span>Дата экзамена</span><input required name="sitting_date" type="date" max={localToday()} className="w-full rounded-xl border border-border bg-surface p-3" /></label><label className="block space-y-1 text-sm"><span>Математика (0–50)</span><input required name="mathematics_score" type="number" min="0" max="50" className="w-full rounded-xl border border-border bg-surface p-3" /></label><label className="block space-y-1 text-sm"><span>Информатика (0–50)</span><input required name="informatics_score" type="number" min="0" max="50" className="w-full rounded-xl border border-border bg-surface p-3" /></label><div className="sm:col-span-3"><Button type="submit" disabled={busy}>{busy ? 'Сохраняю…' : 'Сохранить официальный результат'}</Button></div></form>
        </Card>
      </>}
      {researchActive && <Card className="flex flex-wrap items-center justify-between gap-3 p-4"><p className="flex items-center gap-2 text-sm"><ShieldCheck size={16} />Разрешено использовать псевдонимизированные признаки в исследовании. Это можно отозвать отдельно.</p><Button variant="secondary" size="sm" disabled={busy} onClick={() => void withdrawResearch()}>Отозвать согласие на исследование</Button></Card>}
      {activeConsent && <Card className="flex flex-wrap items-center justify-between gap-3 p-4"><p className="text-sm text-muted">Можно отозвать согласие на хранение и удалить все внесённые официальные результаты.</p><Button variant="danger-ghost" size="sm" disabled={busy} onClick={() => void withdrawDataConsent()}><Trash2 size={15} />Отозвать и удалить результаты</Button></Card>}
      <Card className="space-y-3 p-5"><h2 className="font-bold">Мои результаты</h2>{data.results.length ? data.results.map(result => <article key={result.id} className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3"><div className="flex items-center gap-3"><Award size={18} /><div><p className="font-medium">{result.sitting_date}: {result.mathematics_score} + {result.informatics_score} = {result.mathematics_score + result.informatics_score} / 100</p><p className="text-xs text-muted">Введён учеником, не подтверждён НЦТ</p></div></div><Button variant="danger-ghost" size="sm" disabled={busy} onClick={() => void deleteResult(result.id)}><Trash2 size={15} />Удалить</Button></article>) : <EmptyState icon={<Award size={28} />} title="Результатов пока нет" hint="После экзамена можно внести баллы по математике и информатике." />}</Card>
      {message && <p role="status" className="text-sm text-muted">{message}</p>}
      <p className="text-xs text-muted">Отдельное согласие на исследование можно отозвать. Официальный результат можно удалить из аккаунта; отзыв исследования исключает дальнейшую исследовательскую выгрузку.</p>
    </>}
  </div>
}
