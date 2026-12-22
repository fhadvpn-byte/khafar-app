# -*- coding: utf-8 -*-
"""قواعد تفكيك الخيارات النظامية وصياغة الأسباب المتعددة للمحاضر."""
from __future__ import annotations

from typing import Any

SELECT_PLACEHOLDER = "-- حدد الخيار بدقة --"
MULTISELECT_PLACEHOLDER = "حدد السبب أو المخالفة بدقة"
OFFICIAL_JOINER = " ، بالإضافة إلى "

TRAFFIC_PLATE_VIOLATIONS = [
    "قيادة مركبة بدون لوحات",
    "قيادة مركبة بدون لوحة أمامية",
    "قيادة مركبة بدون لوحة خلفية",
    "طمس معالم لوحة المركبة",
    "إخفاء لوحة المركبة",
    "تركيب لوحات لا تخص المركبة",
]

TRAFFIC_LICENSE_VIOLATIONS = [
    "قيادة مركبة بدون الحصول على رخصة قيادة",
    "قيادة مركبة برخصة قيادة منتهية",
    "عدم حمل رخصة القيادة أثناء القيادة",
    "عدم حمل رخصة السير",
    "قيادة مركبة برخصة سير منتهية",
    "قيادة مركبة برخصة لا تتناسب مع نوع المركبة",
]

TRAFFIC_ARREST_REASONS = [
    "ممارسة التفحيط",
    "عكس اتجاه السير",
    "قطع الإشارة الضوئية الحمراء",
    "عدم التوقف للدورية الرسمية عند التوجيه بذلك",
    "الهروب من نقطة الضبط المروري",
    "الاشتباه بالقيادة في حالة غير طبيعية",
    "تجاوز السرعة النظامية بما يعرض السلامة العامة للخطر",
]

TRAFFIC_PLATE_STATUS = [
    SELECT_PLACEHOLDER,
    "تحمل لوحات رسمية مطابقة",
    *TRAFFIC_PLATE_VIOLATIONS,
]

TRAFFIC_LICENSE_STATUS = [
    SELECT_PLACEHOLDER,
    "يحمل رخصة قيادة سارية المفعول",
    "يحمل رخصة قيادة منتهية الصلاحية",
    "لا يحمل رخصة قيادة",
]

ACCIDENT_LICENSE_STATUS = [
    SELECT_PLACEHOLDER,
    "يحمل رخصة قيادة سارية المفعول",
    "يحمل رخصة قيادة منتهية الصلاحية",
    "لا يحمل رخصة قيادة",
]

ACCIDENT_PLATE_STATUS = [
    SELECT_PLACEHOLDER,
    "تحمل لوحات رسمية مطابقة",
    "بدون لوحات",
    "بلوحة واحدة فقط",
    "لوحات تالفة جراء الحادث",
    "لوحات غير مطابقة للمركبة",
]

ACCIDENT_INSURANCE_STATUS = [
    SELECT_PLACEHOLDER,
    "يوجد تأمين ساري المفعول",
    "لا يوجد تأمين ساري المفعول",
]

ACCIDENT_HOLD_REASONS = [
    "الهروب من موقع الحادث بعد وقوعه",
    "حادث مروري نتج عنه وفاة",
    "حادث مروري نتج عنه إصابة بليغة",
    "عدم إحضار كفيل حضوري",
    "عدم إحضار كفيل غارم",
]

SAIR_SEIZURE_REASONS = [
    *TRAFFIC_PLATE_VIOLATIONS,
    "نزع لوحة المركبة",
    *TRAFFIC_LICENSE_VIOLATIONS,
    *TRAFFIC_ARREST_REASONS,
    "ممارسة الاستعراض المروري الخطر",
    "إزعاج السكان بتعديل العادم",
    "عدم وجود إثبات ملكية للمضبوط",
    "مركبة مطلوبة بتعميم ساري",
    "مخالفة اشتراطات السلامة للشاحنات",
]

ACCIDENT_SEIZE_REASONS = [
    "طمس معالم لوحة المركبة بقصد التمويه",
    "إخفاء لوحة المركبة بقصد التمويه",
    "السير بالمركبة بدون لوحات على الطريق العام",
    "ممارسة التفحيط",
    "ممارسة الاستعراض المروري الخطر",
    "تعديل جوهري في محرك المركبة يخل بالسلامة",
    "تعديل جوهري في هيكل المركبة يخل بالسلامة والسكينة",
    "مركبة مطلوبة بتعميم قبض ساري المفعول",
    "مركبة عليها حجز مروري ساري المفعول",
    "قيادة مركبة بدون الحصول على رخصة قيادة",
    "الاشتباه بالقيادة في حالة غير طبيعية",
    "الحجز على ذمة حادث مروري جسيم",
    *ACCIDENT_HOLD_REASONS,
    "عكس اتجاه السير",
    "قطع الإشارة الضوئية الحمراء",
    "مركبة مهملة تعيق الطريق",
    "مركبة معطلة تعيق الطريق",
    "السائق هارب من موقع الضبط",
    "السائق غير متواجد وقت الضبط",
]

LEGACY_REASON_MAP = {
    "قيادة دراجة آلية بدون لوحات أو رخصة سير": [
        "قيادة مركبة بدون لوحات",
        "عدم حمل رخصة السير",
    ],
    "التفحيط أو الاستعراض المروري وتعريض السلامة للخطر": [
        "ممارسة التفحيط",
        "ممارسة الاستعراض المروري الخطر",
    ],
    "طمس أو إخفاء أو نزع لوحات المركبة": [
        "طمس معالم لوحة المركبة",
        "إخفاء لوحة المركبة",
        "نزع لوحة المركبة",
    ],
    "عدم وجود إثبات ملكية للمركبة أو الدراجة": ["عدم وجود إثبات ملكية للمضبوط"],
    "مركبة مطلوبة / عليها تعميم": ["مركبة مطلوبة بتعميم ساري"],
    "إزعاج السكان وتعديل العادم (الدبة)": ["إزعاج السكان بتعديل العادم"],
    "طمس أو إخفاء معالم لوحات المركبة بقصد التمويه": [
        "طمس معالم لوحة المركبة بقصد التمويه",
        "إخفاء لوحة المركبة بقصد التمويه",
    ],
    "ارتكاب مخالفة التفحيط أو الاستعراض الخطر": [
        "ممارسة التفحيط",
        "ممارسة الاستعراض المروري الخطر",
    ],
    "تعديلات جوهرية في المحرك أو الهيكل تخل بالسلامة والسكينة": [
        "تعديل جوهري في محرك المركبة يخل بالسلامة",
        "تعديل جوهري في هيكل المركبة يخل بالسلامة والسكينة",
    ],
    "مركبة مطلوبة بتعميم قبض أو حجز مروري ساري المفعول": [
        "مركبة مطلوبة بتعميم قبض ساري المفعول",
        "مركبة عليها حجز مروري ساري المفعول",
    ],
    "القيادة بدون رخصة": ["قيادة مركبة بدون الحصول على رخصة قيادة"],
    "قيادة مركبة بدون رخصة قيادة": ["قيادة مركبة بدون الحصول على رخصة قيادة"],
    "الاشتباه بحالة غير طبيعية": ["الاشتباه بالقيادة في حالة غير طبيعية"],
    "الحجز على ذمة حادث جسيم أو هروب": [
        "الحجز على ذمة حادث مروري جسيم",
        "الهروب من موقع الحادث بعد وقوعه",
    ],
    "عكس السير أو قطع الإشارة": [
        "عكس اتجاه السير",
        "قطع الإشارة الضوئية الحمراء",
    ],
    "عكس اتجاه السير على طريق عام": ["عكس اتجاه السير"],
    "مركبة مهملة/معطلة تعيق الطريق": [
        "مركبة مهملة تعيق الطريق",
        "مركبة معطلة تعيق الطريق",
    ],
    "السائق هارب / غير متواجد": [
        "السائق هارب من موقع الضبط",
        "السائق غير متواجد وقت الضبط",
    ],
    "قيادة مركبة بدون لوحات نهائياً": ["قيادة مركبة بدون لوحات"],
    "السير بالمركبة بدون لوحات نهائياً على الطريق العام": [
        "السير بالمركبة بدون لوحات على الطريق العام",
    ],
}

LEGACY_PLATE_STATUS = {
    "بدون لوحات نهائياً": "قيادة مركبة بدون لوحات",
    "قيادة مركبة بدون لوحات نهائياً": "قيادة مركبة بدون لوحات",
    "تحمل لوحة": "تحمل لوحات رسمية مطابقة",
    "لوحة مطموسة / مخفية": "طمس معالم لوحة المركبة",
    "لوحة لا تخص المركبة": "تركيب لوحات لا تخص المركبة",
}

LEGACY_SELECT_MAP = {
    "منوم / مصاب إثر الحادث": "منوم إثر الحادث",
    "قريب المالك / السائق (لحفظ المركبة بسبب إصابة أو وفاة)": "قريب المالك لحفظ المركبة بسبب إصابة",
    "ابن عم / قريب": "ابن عم",
    "كفالة حضورية وغرامية": "كفالة حضورية وغرامية",
    "قيادة مركبة بدون لوحات أو بلوحات مطموسة / غير عائدة لها": "قيادة مركبة بدون لوحات",
    "قيادة مركبة بدون لوحات نهائياً": "قيادة مركبة بدون لوحات",
    "عدم وجود تأمين أو رخصة قيادة مع تكرار المخالفة": "عدم وجود تأمين ساري مع تكرار المخالفة",
    "مركبة مطلوبة أمنياً / معمّم عنها": "مركبة مطلوبة أمنياً بتعميم ساري",
    "مخالفة مرورية موجبة للحجز نظاماً (المادة 74 / 75)": "مخالفة مرورية موجبة للحجز نظاماً",
    "راجع الطوارئ عن طريق ذويه / نقل خاص إثر الحادث": "راجع الطوارئ عن طريق ذويه إثر الحادث",
    "تنازل بعد استلام عوض مالي / اتفاق إصلاح التلفيات": "تنازل بعد استلام عوض مالي",
    "تلف ممتلكات عامة (عمود إنارة / لوحة إرشادية / سياج) جراء حادث": "تلف عمود إنارة جراء حادث",
    "سحب عينة دم وريدية عاجلة لقياس نسبة الكحول والسموم (حالة طوارئ / منوم)": "سحب عينة دم وريدية عاجلة لقياس نسبة الكحول والسموم لحالة طوارئ",
    "إبل (جمل / ناقة)": "جمل",
    "أغنام (ضأن / ماعز)": "ضأن",
    "خيل / فرس": "خيل",
    "حيوان بري / قردة": "حيوان بري",
    "يوجد وسم / شريحة (موضح بالبيان)": "يوجد وسم موضح بالبيان",
    "حيوان غير مملوك بطبيعته (كلب / قط / بري)": "حيوان غير مملوك بطبيعته",
    "مركبة نقل خاص / شاحنة": "مركبة نقل خاص",
    "مجهول / هروب": "مجهول",
    "متوقفة تماماً وتحتاج سحب بسطحة إلى وحدة التموين / الورشة": "متوقفة تماماً وتحتاج سحب بسطحة إلى وحدة التموين والورشة",
    "دراجة آلية (نارية)": "دراجة آلية",
    "الدفاع المدني + العمليات": "الدفاع المدني",
    "حادث مروري جسيم (تحفظ على ذمة التحقيق)": "حادث مروري جسيم يستوجب التحفظ على ذمة التحقيق",
    "المفتاح مرفق + اللوحتان راكبتان على المركبة": "المفتاح مرفق واللوحتان مركبتان على المركبة",
    "تركيب لوحات غير عائدة للمركبة": "تركيب لوحات لا تخص المركبة",
    "الهروب من موقع الحادث وضبط المركبة لاحقاً": "الهروب من موقع الحادث بعد وقوعه",
    "قيادة مركبة بدون رخصة قيادة مع تكرار المخالفة": "قيادة مركبة بدون الحصول على رخصة قيادة مع تكرار المخالفة",
    "عدم تسليم المركبة أو إخراجها إلا بخطاب رسمي معتمد من قسم مرور العارضة": "عدم تسليم المركبة وعدم إخراجها إلا بخطاب رسمي معتمد من قسم مرور العارضة",
    "الإرهاق أو النعاس": "الإرهاق أثناء القيادة",
    "التفحيط أو القيادة بتهور": "ممارسة التفحيط",
    "انفجار أو تلف الإطار": "انفجار الإطار",
    "خلل فني بالمكابح أو المقود": "خلل فني بالمكابح",
    "وجود حفريات أو عوائق": "وجود حفريات في الطريق",
    "قيادة غير مؤهل للقيادة": "قيادة شخص غير مؤهل للقيادة",
}


def as_choice_list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        raw_items = [str(item).strip() for item in value]
    else:
        text = str(value or "").strip()
        if not text or text in {"-", "....................", SELECT_PLACEHOLDER}:
            return []
        raw_items = _split_saved_choices(text)
    out: list[str] = []
    for item in raw_items:
        if not item or item == SELECT_PLACEHOLDER:
            continue
        mapped = LEGACY_REASON_MAP.get(item)
        candidates = mapped if mapped else [LEGACY_SELECT_MAP.get(item, item)]
        for candidate in candidates:
            if candidate and candidate not in out and candidate != SELECT_PLACEHOLDER:
                out.append(candidate)
    return out


def _split_saved_choices(text: str) -> list[str]:
    cleaned = str(text or "").strip()
    if not cleaned:
        return []
    if OFFICIAL_JOINER in cleaned or "، بالإضافة إلى " in cleaned:
        joiner = OFFICIAL_JOINER if OFFICIAL_JOINER in cleaned else "، بالإضافة إلى "
        parts = []
        for chunk in cleaned.split(joiner):
            piece = chunk.strip()
            if ") " in piece[:6]:
                piece = piece.split(") ", 1)[1].strip()
            if piece:
                parts.append(piece)
        return parts or [cleaned]
    for sep in (" + ", " | "):
        if sep in cleaned:
            return [part.strip() for part in cleaned.split(sep) if part.strip()]
    return [cleaned]


def format_official_choices(value: Any) -> str:
    items = as_choice_list(value)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return OFFICIAL_JOINER.join(items)


def display_choice(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        return format_official_choices(value)
    text = str(value or "").strip()
    if not text or text == SELECT_PLACEHOLDER:
        return ""
    if text in LEGACY_REASON_MAP or OFFICIAL_JOINER in text or "، بالإضافة إلى " in text or " + " in text:
        formatted = format_official_choices(text)
        return formatted or text
    mapped_plate = LEGACY_PLATE_STATUS.get(text)
    if mapped_plate:
        return mapped_plate
    return LEGACY_SELECT_MAP.get(text, text)


def migrate_select_value(value: Any, options: list[str]) -> str:
    text = str(value or "").strip()
    if isinstance(value, (list, tuple)):
        items = as_choice_list(value)
        text = items[0] if items else ""
    text = LEGACY_PLATE_STATUS.get(text, LEGACY_SELECT_MAP.get(text, text))
    if text in options:
        return text
    mapped_list = LEGACY_REASON_MAP.get(str(value or "").strip())
    if mapped_list:
        for item in mapped_list:
            if item in options:
                return item
    return ""


def migrate_multiselect_value(value: Any, options: list[str]) -> list[str]:
    items = as_choice_list(value)
    valid = [item for item in items if item in options]
    if valid:
        return valid
    text = str(value or "").strip() if not isinstance(value, (list, tuple)) else ""
    if text and text in options:
        return [text]
    return []


def choice_is_unset(value: Any) -> bool:
    if isinstance(value, (list, tuple, set)):
        return not as_choice_list(value)
    text = str(value or "").strip()
    return (not text) or text == SELECT_PLACEHOLDER


def required_choice_errors(fields: list[dict] | None, values: dict | None) -> list[str]:
    values = values or {}
    errors: list[str] = []
    for field in fields or []:
        if not field.get("require_choice"):
            continue
        key = str(field.get("key") or "")
        if not key:
            continue
        if choice_is_unset(values.get(key)):
            errors.append(str(field.get("label") or key))
    return errors


def with_placeholder(options: list[str] | None) -> list[str]:
    opts = [str(item) for item in (options or []) if str(item) != SELECT_PLACEHOLDER]
    return [SELECT_PLACEHOLDER] + opts


def stringify_choice_value(value: Any) -> Any:
    if isinstance(value, (list, tuple, set)):
        if value and all(isinstance(item, str) or item is None for item in value):
            return format_official_choices(value)
        return value
    if isinstance(value, str) and value.strip() == SELECT_PLACEHOLDER:
        return ""
    return value


def stringify_fields_map(fields: dict | None) -> dict:
    out = dict(fields or {})
    for key, value in list(out.items()):
        if str(key).startswith("__"):
            continue
        out[key] = stringify_choice_value(value)
    return out
