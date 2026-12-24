'use client'

import { useState, type FormEvent } from 'react'
import useSWR from 'swr'
import { fetcher } from '@/lib/api'
import { Button, Card } from '@/components/ui'

type Subject = 'mathematics' | 'informatics'
type TopicEvidence = { subject: Subject; topic_code: string; label: string; observed_accuracy: number | null; question_count: number }
type Preparation = {
  as_of: string
  model_status: string
  forecast: {
    subjects: Record<Subject, { score: number | null; interval: number[] | null; method: string; calibration_count: number }>
    total_score: number | null
    total_interval: number[] | null
    nominal_coverage: number | null
  }
  plan: {
    blocks: { subject: Subject; topic_code: string; label: string; minutes: number; observed_accuracy: number | null; question_count: number; activity: string }[]
    method_observations: Record<string, { sessions: number; minutes: number; unseen_questions: number; observed_accuracy: number | null }>
    strongest_observed_topics: TopicEvidence[]
    weakest_observed_topics: TopicEvidence[]
    method_trends: { subject: Subject; topic_code: string; label: string; method: string; first_questions: number; last_questions: number; active_minutes_between_checks: number; observed_percentage_points_per_hour: number }[]
    readiness: string
  }
}

const subjects: Record<Subject, string> = { mathematics: 'Математика', informatics: 'Информатика' }
const methods: Record<string, string> = {
  retrieval_practice: 'Самопроверка', spaced_practice: 'Интервальное повторение',
  worked_examples: 'Разбор примеров', video_lesson: 'Видеоуроки', reading_notes: 'Конспекты',
  mixed_practice: 'Смешанная практика', other: 'Другой метод',
}
const readiness: Record<string, string> = {
  target_not_set: 'Укажите целевой балл для сравнения.',
  insufficient_data: 'Недостаточно результатов для оценки.',
  baseline_only: 'Есть только ориентир по пробнику. Погрешность не откалибрована.',
  interval_above_target: 'Интервал находится на уровне цели или выше.',
  interval_below_target: 'Интервал ниже цели.',
  interval_overlaps_target: 'Цель попадает в интервал оценки.',
}
const range = (values: number[] | null) => values ? `${values[0]}–${values[1]}` : 'нет калибровки'

export function PreparationPanel() {
  const [minutes, setMinutes] = useState('60')
  const [target, setTarget] = useState('')
  const [query, setQuery] = useState('available_minutes=60')
  const { data, error, isLoading } = useSWR<Preparation>(`/ent-trial/my-preparation-plan?${query}`, fetcher)

  function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const params = new URLSearchParams({ available_minutes: minutes })
    if (target !== '') params.set('target', target)
    setQuery(params.toString())
  }

  return <Card className="space-y-5 p-5">
    <div><h2 className="text-xl font-bold">Оценка и план подготовки</h2>
      <p className="text-sm text-muted">Профильная пара оценивается из 100 баллов. Результат не гарантирует сдачу ЕНТ.</p></div>
    <form onSubmit={update} className="flex flex-wrap items-end gap-3">
      <label className="space-y-1 text-sm">Время на занятия, мин
        <input className="block rounded-lg border border-border p-2" type="number" min="15" max="240" required value={minutes} onChange={e => setMinutes(e.target.value)} />
      </label>
      <label className="space-y-1 text-sm">Цель из 100 (необязательно)
        <input className="block rounded-lg border border-border p-2" type="number" min="0" max="100" value={target} onChange={e => setTarget(e.target.value)} />
      </label>
      <Button type="submit">Обновить план</Button>
    </form>
    {isLoading && <p>Загрузка...</p>}
    {error && <p>Не удалось загрузить план подготовки.</p>}
    {data && <>
      <div className="space-y-2">
        <p className="text-lg font-semibold">Оценка: {data.forecast.total_score ?? 'нет данных'} / 100</p>
        <p className="text-sm">Интервал: {range(data.forecast.total_interval)}</p>
        <p className="text-sm text-muted">{data.model_status === 'loaded' ? 'Используется локальная модель.' : 'Используется ориентир по последнему полному пробнику.'} {readiness[data.plan.readiness]}</p>
        <div className="grid gap-2 sm:grid-cols-2">{(Object.keys(subjects) as Subject[]).map(subject =>
          <div key={subject} className="rounded-lg border border-border p-3">
            <p className="font-semibold">{subjects[subject]}: {data.forecast.subjects[subject].score ?? 'нет данных'} / 50</p>
            <p className="text-sm">Интервал: {range(data.forecast.subjects[subject].interval)}</p>
          </div>)}</div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {([['Наибольшая точность', data.plan.strongest_observed_topics], ['Темы для повторения', data.plan.weakest_observed_topics]] as const).map(([title, topics]) =>
          <div key={title} className="rounded-lg border border-border p-3">
            <h3 className="font-semibold">{title}</h3>
            {topics.length === 0 ? <p className="text-sm text-muted">Нет размеченных ответов.</p> : topics.map(topic =>
              <p key={topic.topic_code} className="text-sm">{subjects[topic.subject]} · {topic.label} · {Math.round((topic.observed_accuracy ?? 0) * 100)}% ({topic.question_count})</p>)}
          </div>)}
      </div>
      <div className="space-y-2"><h3 className="font-semibold">План занятий</h3>
        <p className="text-sm text-muted">Темы выбраны по наблюдаемой точности. При отсутствии ответов сначала нужна диагностика.</p>
        {data.plan.blocks.map(block => <div key={block.topic_code} className="rounded-lg border border-border p-3">
          <p className="font-medium">{subjects[block.subject]} · {block.label} · {block.minutes} мин</p>
          <p className="text-sm text-muted">{block.activity === 'diagnostic' ? 'Диагностические задания' : 'Самопроверка на новых заданиях'} · {block.question_count} заданий{block.observed_accuracy !== null ? ` · ${Math.round(block.observed_accuracy * 100)}%` : ''}</p>
        </div>)}
      </div>
      <div className="space-y-2"><h3 className="font-semibold">Наблюдения по методам за 30 дней</h3>
        {Object.entries(data.plan.method_observations).filter(([, value]) => value.sessions > 0).map(([key, value]) =>
          <p className="text-sm" key={key}>{methods[key] ?? key} · {value.minutes} мин · {value.unseen_questions} новых заданий · {value.observed_accuracy === null ? 'нет проверки' : `${Math.round(value.observed_accuracy * 100)}%`}</p>)}
        {data.plan.method_trends.map(trend => <p className="text-sm" key={`${trend.topic_code}-${trend.method}`}>
          {trend.label} · {methods[trend.method]} · {trend.observed_percentage_points_per_hour} п.п./ч между проверками ({trend.first_questions} и {trend.last_questions} заданий)
        </p>)}
        <p className="text-sm text-muted">Эти наблюдения не доказывают, что метод вызвал улучшение. После занятий пройдите новый полный пробник для обновления оценки.</p>
      </div>
    </>}
  </Card>
}
