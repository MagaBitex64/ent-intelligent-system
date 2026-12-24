'use client'

import Link from 'next/link'
import useSWR from 'swr'
import { ArrowLeft, BarChart3 } from 'lucide-react'

import { fetcher } from '@/lib/api'
import { Button, Card, EmptyState, ErrorState, PageHeader, ProgressBar, Spinner } from '@/components/ui'
import { PreparationPanel } from './preparation-panel'

type TopicResult = {
  code: string
  label: string
  order: number
  earned_points: number
  possible_points: number
  observed_percentage: number | null
  question_exposures: number
  attempts_with_data: number
}

type SubjectResult = {
  subject: 'mathematics' | 'informatics'
  label: string
  earned_points: number
  possible_points: number
  observed_percentage: number | null
  tagged_questions: number
  all_questions: number
  untagged_questions: number
  tag_coverage_percentage: number
  topics: TopicResult[]
}

type TopicAnalytics = {
  scope: { combination: 'infmat'; subjects: string[]; max_score: number }
  completed_full_attempts: number
  forecast_baseline: {
    method: 'latest_full_mock'
    subject_scores: Record<'mathematics' | 'informatics', number | null>
    total_score: number | null
    recent_three_mock_ranges: Record<'mathematics' | 'informatics', { mock_count: number; minimum: number | null; maximum: number | null }>
    official_outcome_calibrated: boolean
    interpretation: string
  }
  subjects: SubjectResult[]
  interpretation: string
}

export default function EntTopicAnalyticsPage() {
  const { data, error, isLoading } = useSWR<TopicAnalytics>('/ent-trial/my-topic-analytics', fetcher)

  if (isLoading) return <Spinner className="mt-20" />

  return <div className="mx-auto max-w-6xl space-y-6">
    <PageHeader
      eyebrow="ПОДГОТОВКА К ЕНТ · ПРОФИЛЬНАЯ ПАРА"
      title="Математика и информатика"
      description="Результаты по темам из завершённых полных пробников."
      actions={<div className="flex flex-wrap gap-2"><Button asChild variant="secondary"><Link href="/ent-trial"><ArrowLeft size={16} />К пробникам</Link></Button><Button asChild variant="secondary"><Link href="/ent-trial/study-log">Журнал подготовки</Link></Button><Button asChild><Link href="/ent-trial/official-results">Официальные результаты</Link></Button></div>}
    />
    {error ? <ErrorState message={error.message || 'Не удалось загрузить аналитику.'} /> : !data ? null : <>
      <PreparationPanel />
      <Card className="space-y-2 border-primary/20 bg-primary-soft/30 p-5">
        <div className="flex flex-wrap items-center gap-2 text-sm font-semibold"><BarChart3 size={17} />{data.completed_full_attempts} завершённых полных пробников</div>
        <p className="text-sm text-muted">{data.interpretation}</p>
      </Card>
      {data.forecast_baseline.total_score !== null && <Card className="space-y-4 p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-lg font-bold">Базовый ориентир по последнему пробнику</h2><p className="text-xl font-bold text-primary">{data.forecast_baseline.total_score} / 100 баллов</p></div>
        <div className="grid gap-3 sm:grid-cols-2">{(['mathematics', 'informatics'] as const).map(subject => {
          const range = data.forecast_baseline.recent_three_mock_ranges[subject]
          const label = subject === 'mathematics' ? 'Математика' : 'Информатика'
          const score = data.forecast_baseline.subject_scores[subject]
          return <div key={subject} className="rounded-xl border border-border p-4"><p className="font-semibold">{label}: {score ?? '—'} / 50</p><p className="mt-1 text-sm text-muted">{range.mock_count > 1 && range.minimum !== null && range.maximum !== null ? `Разброс последних ${range.mock_count} пробников: ${range.minimum}–${range.maximum} баллов.` : 'Для сравнения пока недостаточно результатов.'}</p></div>
        })}</div>
        <p className="text-sm text-muted">{data.forecast_baseline.interpretation} Количество и разброс пробников не заменяют оценку погрешности на реальных результатах.</p>
      </Card>}
      {data.completed_full_attempts === 0 ? <EmptyState icon={<BarChart3 size={30} />} title="Пока нет полных пробников по связке ИМ" hint="Завершите полный пробный вариант по математике и информатике, чтобы увидеть результаты по размеченным темам." /> :
        <div className="space-y-6">{data.subjects.map(subject => <Card key={subject.subject} className="space-y-5 p-5 sm:p-6">
          <header className="space-y-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-xl font-bold">{subject.label}</h2>
              <p className="text-lg font-bold text-primary">{subject.earned_points} / {subject.possible_points} баллов по размеченным вопросам</p>
            </div>
            {subject.observed_percentage !== null && <>
              <ProgressBar value={subject.observed_percentage} />
              <p className="text-right text-sm text-muted">Набранная доля баллов: {subject.observed_percentage}%</p>
            </>}
            <p className="text-sm text-muted">Размечено тем: {subject.tagged_questions} из {subject.all_questions} вопросов ({subject.tag_coverage_percentage}%).</p>
            {subject.untagged_questions > 0 && <p className="rounded-lg bg-warning/10 px-3 py-2 text-sm">{subject.untagged_questions} вопросов без темы. Они не включены в разбивку по темам; обновите разметку банка.</p>}
          </header>
          <div className="grid gap-3 md:grid-cols-2">
            {subject.topics.map(topic => <article key={topic.code} className="space-y-2 rounded-xl border border-border p-4">
              <div className="flex items-start justify-between gap-3">
                <h3 className="text-sm font-semibold">{topic.label}</h3>
                <span className="shrink-0 text-xs text-muted">{topic.question_exposures} заданий · {topic.attempts_with_data} пробников</span>
              </div>
              {topic.observed_percentage === null ? <p className="text-sm text-muted">Пока нет размеченных ответов по этой теме.</p> : <>
                <ProgressBar value={topic.observed_percentage} />
                <p className="text-right text-sm font-medium">{topic.earned_points} / {topic.possible_points} баллов · {topic.observed_percentage}%</p>
              </>}
            </article>)}
          </div>
        </Card>)}</div>}
    </>}
  </div>
}
