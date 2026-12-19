"""Official 2026 NTC topic map for the Mathematics + Informatics diploma scope."""

TOPIC_TAXONOMY = {
    "mathematics": [
        ("mathematics_01", "01 · Радикалы, числовые и буквенные выражения"),
        ("mathematics_02", "02 · Степени"),
        ("mathematics_03", "03 · Тригонометрия"),
        ("mathematics_04", "04 · Алгебраические выражения и преобразования"),
        ("mathematics_05", "05 · Линейные, квадратные и дробно-рациональные уравнения"),
        ("mathematics_06", "06 · Тригонометрические и иррациональные уравнения"),
        ("mathematics_07", "07 · Показательные и логарифмические уравнения"),
        ("mathematics_08", "08 · Линейные и нелинейные системы уравнений"),
        ("mathematics_09", "09 · Тригонометрические, иррациональные, показательные и логарифмические системы"),
        ("mathematics_10", "10 · Линейные, квадратные, рациональные и другие неравенства"),
        ("mathematics_11", "11 · Системы неравенств"),
        ("mathematics_12", "12 · Арифметическая и геометрическая прогрессии"),
        ("mathematics_13", "13 · Начала анализа и математическое моделирование"),
        ("mathematics_14", "14 · Планиметрия: геометрические фигуры"),
        ("mathematics_15", "15 · Планиметрия: метрические соотношения, векторы и преобразования"),
        ("mathematics_16", "16 · Стереометрия: геометрические фигуры в пространстве"),
        ("mathematics_17", "17 · Стереометрия: метрические соотношения"),
        ("mathematics_18", "18 · Векторы и преобразования в пространстве"),
    ],
    "informatics": [
        ("informatics_01", "01 · Устройства компьютера"),
        ("informatics_02", "02 · Компьютерные сети и информационная безопасность"),
        ("informatics_03", "03 · Представление, измерение и кодирование информации"),
        ("informatics_04", "04 · Системы счисления"),
        ("informatics_05", "05 · Логические основы компьютера"),
        ("informatics_06", "06 · Программирование алгоритмов на Python"),
        ("informatics_07", "07 · Функции, рекурсия, строки, файлы, сортировка и графы"),
        ("informatics_08", "08 · Аппаратное и программное обеспечение"),
        ("informatics_09", "09 · Реляционные базы данных"),
        ("informatics_10", "10 · Разработка баз данных и SQL-запросы"),
        ("informatics_11", "11 · ИТ-тенденции, стартапы и 3D-моделирование"),
        ("informatics_12", "12 · Создание и преобразование информационных объектов"),
        ("informatics_13", "13 · Веб-проектирование"),
    ],
}

TOPIC_LABELS = {
    subject: {code: label for code, label in topics}
    for subject, topics in TOPIC_TAXONOMY.items()
}


def public_taxonomy():
    return {
        subject: [
            {"code": code, "label": label, "order": index}
            for index, (code, label) in enumerate(topics, start=1)
        ]
        for subject, topics in TOPIC_TAXONOMY.items()
    }


def topic_is_valid(subject, topic_code):
    return topic_code in TOPIC_LABELS.get(subject, {})
