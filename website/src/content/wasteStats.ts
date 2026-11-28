import { calculateSharePercent } from '../lib/logic'

export interface WasteMetric {
  id: string
  value: string
  label: string
  detail: string
  sourceLabel: string
  sourceUrl: string
}

export interface WasteComparison {
  id: string
  title: string
  unit: string
  bulgaria: number
  euAverage: number
  maxValue: number
  note: string
}

export const WASTE_SOURCES = {
  nsi: {
    name: 'НСИ — Битови отпадъци (2024 г.)',
    url: 'https://www.nsi.bg/statistical-data/70/263',
    updated: 'данни към 17.02.2026 г.',
  },
  bglobal: {
    name: 'BusinessGlobal / Евростат',
    url: 'https://bglobal.bg/116181-bylgariq-ostava-shampion-po-izhvyrleni',
    updated: 'октомври 2026 г.',
  },
} as const

export const NSI_2024 = {
  totalMunicipalThousandTonnes: 3192,
  directlyLandfilledThousandTonnes: 705,
  pretreatedThousandTonnes: 2207,
  recycledThousandTonnes: 281,
  perCapitaKg: 496,
  facilitiesCount: 75,
  landfillAreaDecares: 2538,
  remainingCapacityThousandM3: 13947,
  organizedCollectionPercent: 99.9,
} as const

export const RECYCLING_SHARE_PERCENT = calculateSharePercent(
  NSI_2024.recycledThousandTonnes,
  NSI_2024.totalMunicipalThousandTonnes,
)

export const WASTE_METRICS: WasteMetric[] = [
  {
    id: 'per-capita',
    value: '496 кг',
    label: 'битови отпадъци на човек',
    detail: 'Образувани годишно в България през 2024 г. (+5 кг спрямо 2023 г.).',
    sourceLabel: 'НСИ, 2024',
    sourceUrl: WASTE_SOURCES.nsi.url,
  },
  {
    id: 'landfill-share',
    value: '91,4%',
    label: 'отиват на депа',
    detail: 'Най-висок дял на депониране в ЕС при средно европейско ниво от 37,8%.',
    sourceLabel: 'Евростат / BGlobal',
    sourceUrl: WASTE_SOURCES.bglobal.url,
  },
  {
    id: 'recycled-share',
    value: `${RECYCLING_SHARE_PERCENT.toLocaleString('bg-BG')}%`,
    label: 'директно за рециклиране',
    detail: 'Едва 281 хил. тона от общо 3 192 хил. тона битови отпадъци за 2024 г.',
    sourceLabel: 'НСИ, 2024',
    sourceUrl: WASTE_SOURCES.nsi.url,
  },
  {
    id: 'landfill-area',
    value: '2 538 дка',
    label: 'площ на депа и инсталации',
    detail: '75 съоръжения в страната с остатъчен капацитет 13 947 хил. куб. м.',
    sourceLabel: 'НСИ, 2024',
    sourceUrl: WASTE_SOURCES.nsi.url,
  },
]

export const WASTE_COMPARISONS: WasteComparison[] = [
  {
    id: 'landfill-rate',
    title: 'Дял на депонираните отпадъци',
    unit: '%',
    bulgaria: 91.4,
    euAverage: 37.8,
    maxValue: 100,
    note: 'България е на първо място в ЕС по депониране на сметища.',
  },
  {
    id: 'non-mineral-per-capita',
    title: 'Отпадъци на човек (без минни и строителни минерални)',
    unit: ' кг',
    bulgaria: 2881,
    euAverage: 1697,
    maxValue: 3200,
    note: 'Сред първите три държави в ЕС по образувани отпадъци на глава от населението.',
  },
]
