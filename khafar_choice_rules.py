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

SAIR_DRIVER_STATUS = [
    SELECT_PLACEHOLDER,
    "تم ضبطه في الموقع",
    "ضبط المركبة دون قائد",
    "هروب القائد قبل الضبط",
    "هروب القائد من موقع الضبط",
    "مركبة متوقفة دون سائق",
    "طرف هارب أو مجهول",
]

ACCIDENT_DRIVER_STATUS = [
    SELECT_PLACEHOLDER,
    "تم ضبطه في الموقع",
    "ضبط المركبة دون قائد",
    "هروب القائد قبل الضبط",
    "مركبة متوقفة دون سائق",
    "طرف هارب أو مجهول",
]

ACCIDENT_KIND_OPTIONS = [
    SELECT_PLACEHOLDER,
    "حادث بين طرفين أو أكثر",
    "حادث طرف واحد بانقلاب",
    "حادث طرف واحد باصطدام بجسم ثابت",
    "طرف من المشاة",
]

ACCIDENT_RESULT_OPTIONS = [
    SELECT_PLACEHOLDER,
    "تلفيات مادية فقط",
    "إصابات بشرية",
    "وفاة",
    "إصابات ووفاة",
]

BAIL_KIND_OPTIONS = [
    SELECT_PLACEHOLDER,
    "كفالة حضورية",
    "كفالة غرامية",
    "كفالة حضورية وغرامية",
    "تعهد شخصي",
]

ABSENT_DRIVER_SIGNATURE = "ضبطت دون قائد / غير متواجد وقت الضبط"
NO_PLATE_VALUE = "بدون لوحات"
PEDESTRIAN_NA = "لا ينطبق (طرف من المشاة)"
SINGLE_PARTY_NA = "لا يوجد طرف آخر (حادث مفرد)"
DAMAGE_ONLY_NA = "لا ينطبق (تلفيات مادية فقط)"
NO_INSURANCE_NA = "لا يوجد تأمين ساري المفعول"
PERSONAL_UNDERTAKING_NA = "تعهد شخصي من الطرف دون كفيل ضامن"

_ABSENT_DRIVER_TOKENS = (
    "ضبط المركبة دون قائد",
    "هروب القائد قبل الضبط",
    "هروب القائد من موقع الضبط",
    "مركبة متوقفة دون سائق",
    "طرف هارب أو مجهول",
    "السائق هارب من موقع الضبط",
    "السائق غير متواجد وقت الضبط",
    "مركبة متروكة",
    "وفاة قائد المركبة",
)
_NO_PLATE_TOKENS = (
    "بدون لوحات",
    "بلا لوحات",
    "قيادة مركبة بدون لوحات",
    "السير بالمركبة بدون لوحات",
)
_COMBINED_PLATE_FORMS = {
    "decl_fault",
    "decl_statement",
    "decl_hit_run",
    "decl_handover",
    "decl_flee_waiver",
    "decl_animal_hit",
    "min_inspection",
    "min_seizure",
    "min_wrong_viol",
    "min_incident",
    "med_morgue",
    "med_toxicology",
    "decl_accident_bail",
}
_PRESENT_SIGNER_FORMS = {
    "decl_statement",
    "decl_fault",
    "decl_hit_run",
    "decl_handover",
    "decl_settlement",
    "decl_flee_waiver",
    "decl_animal_hit",
    "med_injury",
    "med_morgue",
    "med_toxicology",
    "decl_accident_bail",
}
_DRIVER_ABSENCE_FORMS = {
    "min_inspection",
    "min_seizure",
    "min_incident",
    "abu_arish_impound",
}
_PEDESTRIAN_TOKENS = ("مشاة", "عابر طريق", "عابر")
_NON_DRIVER_SPEAKER_TOKENS = (
    "شاهد",
    "مشاة",
    "عابر",
    "مالك مركبة متوقفة",
    "عين متضررة",
    "راكب",
    "مرافق",
)
_DRIVER_IDENTITY_KEYS = (
    "party_name",
    "party_id",
    "party_phone",
    "driver_name",
    "driver_id",
    "driver_id_nat",
    "driver_phone",
    "driver_license_status",
    "bail_license_status",
)
_PLATE_NUMBER_KEYS = (
    "plate_no",
    "vehicle_plate_type",
)
_INSURANCE_DETAIL_KEYS = (
    "insurance_company",
    "insurance_policy",
    "bail_insurance_company",
    "bail_insurance_policy",
)
_INJURY_DETAIL_KEYS = (
    "hospital_name",
    "medical_report",
    "injury_detail",
    "injured_count",
)
_GUARANTOR_KEYS = (
    "guarantor_name",
    "guarantor_id",
    "guarantor_phone_rel",
    "guarantor_work_addr",
)
_SECOND_PARTY_KEYS = ("other_party",)
_VEHICLE_PARTY_KEYS = (
    "plate_no",
    "vehicle_plate_status",
    "driver_license_status",
    "insurance_status",
    "insurance_company",
    "insurance_policy",
    "vehicle_desc",
)

ACCIDENT_HOLD_REASONS = [
    "الهروب من موقع الحادث بعد وقوعه",
    "حادث مروري نتج عنه وفاة",
    "حادث مروري نتج عنه إصابة بليغة",
    "عدم إحضار كفيل حضوري",
    "عدم إحضار كفيل غارم",
]

REVIEW_ID_TYPES = [
    SELECT_PLACEHOLDER,
    "هوية وطنية",
    "هوية مقيم",
    "هوية زائر",
    "جواز سفر",
]
REVIEW_SAIR_ROLES = [
    SELECT_PLACEHOLDER,
    "سائق الطرف الأول",
    "سائق الطرف الثاني",
    "سائق طرف مشارك في الحادث",
    "قائد المركبة",
    "مالك المركبة",
    "المفوض بقيادة المركبة",
    "راكب مرافق",
    "مشاة",
    "صاحب منزل متضرر",
    "صاحب محل تجاري متضرر",
    "صاحب ممتلكات ثابتة متضررة",
    "ممثل جهة حكومية متضررة",
    "وكيل شرعي مفوض",
    "ولي أمر طرف في الحادث",
]
REVIEW_ACCIDENT_ROLES = [
    SELECT_PLACEHOLDER,
    "سائق الطرف الأول",
    "سائق الطرف الثاني",
    "سائق طرف مشارك في الحادث",
    "مالك المركبة",
    "راكب مرافق",
    "مشاة",
    "صاحب منزل متضرر",
    "صاحب محل تجاري متضرر",
    "صاحب ممتلكات ثابتة متضررة",
    "ممثل جهة حكومية متضررة",
    "وكيل شرعي مفوض",
    "ولي أمر طرف في الحادث",
]
REVIEW_PROPERTY_ROLES = (
    "صاحب منزل متضرر",
    "صاحب محل تجاري متضرر",
    "صاحب ممتلكات ثابتة متضررة",
    "ممثل جهة حكومية متضررة",
)
REVIEW_REPRESENTATIVE_ROLES = (
    "وكيل شرعي مفوض",
    "ولي أمر طرف في الحادث",
)
REVIEW_REPRESENTED_VEHICLE = "طرف مرتبط بمركبة في الحادث"
REVIEW_REPRESENTED_PEDESTRIAN = "طرف مشاة بدون مركبة"
REVIEW_REPRESENTED_PROPERTY = "صاحب منزل وممتلكات متضررة بدون مركبة"
REVIEW_REPRESENTED_KINDS = [
    SELECT_PLACEHOLDER,
    REVIEW_REPRESENTED_VEHICLE,
    REVIEW_REPRESENTED_PEDESTRIAN,
    REVIEW_REPRESENTED_PROPERTY,
]
NO_VEHICLE_ROLE_TOKENS = (
    "مشاة",
    "عابر طريق",
    "عابر",
    "صاحب منزل متضرر",
    "صاحب محل تجاري متضرر",
    "صاحب ممتلكات ثابتة متضررة",
    "ممثل جهة حكومية متضررة",
    "مالك سور منزل متضرر",
    "ممثل سور منشأة تجارية متضرر",
    REVIEW_REPRESENTED_PROPERTY,
    "عين متضررة",
    "أحد المشاة",
    "صاحب سور منزل",
    "صاحب محل تجاري",
    "جهة ملكية عامة",
)

HIT_RUN_PARTY_ROLES = [
    SELECT_PLACEHOLDER,
    "قائد مركبة",
    "أحد المشاة",
    "صاحب سور منزل",
    "صاحب محل تجاري",
    "جهة ملكية عامة",
]
HIT_RUN_VEHICLE_KINDS = [
    SELECT_PLACEHOLDER,
    "سيارة سيدان",
    "مركبة بيك أب",
    "مركبة جيب",
    "شاحنة",
    "دراجة نارية",
    "حافلة",
]
HIT_RUN_ACCIDENT_KINDS = [
    SELECT_PLACEHOLDER,
    "صدم مركبة متحركة",
    "صدم مركبة متوقفة",
    "تصادم عدة مركبات",
    "صدم دراجة نارية",
    "صدم مشاة أثناء العبور",
    "صدم مشاة بجانب الطريق",
    "صدم سور منزل",
    "صدم واجهة محل تجاري",
    "صدم بوابة عقار",
    "صدم عمود إنارة",
    "صدم لوحة إرشادية",
    "صدم حاجز خرساني",
    "صدم رصيف",
    "صدم إشارة ضوئية",
]
HIT_RUN_FLEE_DIRS = [
    SELECT_PLACEHOLDER,
    "شمالاً",
    "جنوباً",
    "شرقاً",
    "غرباً",
    "شمال شرق",
    "شمال غرب",
    "جنوب شرق",
    "جنوب غرب",
]
HIT_RUN_PATROL_OPTIONS = [
    SELECT_PLACEHOLDER,
    "نعم",
    "لا",
]
HIT_RUN_KROKY_METHODS = [
    SELECT_PLACEHOLDER,
    "رسم كروكي تفاعلي ذكي",
    "إرفاق صورة كروكي جاهزة",
    "مربع فارغ للرسم اليدوي بعد الطباعة",
]
HIT_RUN_KROKY_INTERACTIVE = "رسم كروكي تفاعلي ذكي"
HIT_RUN_KROKY_ATTACH = "إرفاق صورة كروكي جاهزة"
HIT_RUN_KROKY_BLANK = "مربع فارغ للرسم اليدوي بعد الطباعة"
HIT_RUN_NO_VEHICLE_NA = "لا ينطبق (طرف متضرر بلا مركبة)"
WALL_HOME_WAIVER = "تنازل عن تلفيات سور منزل"
WALL_SHOP_WAIVER = "تنازل عن تلفيات سور تجاري"
WALL_HOME_ROLE = "مالك سور منزل متضرر"
WALL_SHOP_ROLE = "ممثل سور منشأة تجارية متضرر"
WALL_WAIVER_SUBJECTS = (
    "تنازل بين مركبات الأطراف",
    WALL_HOME_WAIVER,
    WALL_SHOP_WAIVER,
)
WALL_CAPACITY_OPTIONS = (
    "مالك العقار أصالة عن نفسه",
    "وكيل شرعي بموجب وكالة سارية",
    "مفوض رسمي معتمد عن المنشأة",
)
WALL_OWNERSHIP_OPTIONS = (
    "صك ملكية عقاري",
    "حجة استحكام",
    "عقد إيجار موثق متضمن تفويض المالك",
    "مشهد ملكية معتمد",
)
WALL_DAMAGE_OPTIONS = (
    "تضرر البلوك واللياسة",
    "سقوط جزء من السور",
    "تضرر الواجهة والدهان",
    "تضرر أعمدة خرسانية",
    "تضرر البوابة الملحقة بالسور",
)
WALL_BASIS_OPTIONS = (
    "تنازل تام لوجه الله تعالى دون مقابل",
    "تنازل بعد استلام قيمة الإصلاح نقداً",
    "تنازل بعد استلام قيمة الإصلاح بحوالة بنكية",
    "تنازل مقابل التزام الطرف المتسبب بإصلاح السور وإعادته لحالته السابقة",
)
PROPERTY_OWNER_NA = "لا ينطبق (طرف صاحب عين متضررة بدون مركبة)"
REVIEW_ATTENDANCE_TIMES = [
    SELECT_PLACEHOLDER,
    "الساعة الثامنة صباحاً (08:00 ص)",
    "الساعة التاسعة صباحاً (09:00 ص)",
    "الساعة العاشرة صباحاً (10:00 ص)",
    "الساعة الحادية عشرة صباحاً (11:00 ص)",
    "خلال أوقات الدوام الرسمي الصباحي",
]
REVIEW_SAIR_REASONS = [
    "استكمال إجراءات مخالفة مرورية مرصودة",
    "إحضار أصل رخصة القيادة",
    "إحضار أصل رخصة السير للمركبة",
    "إثبات ملكية المركبة بالوثائق الرسمية",
    "استكمال إجراءات المركبة المحجوزة",
    "معالجة ملاحظة لوحات المركبة نظاماً",
    "العرض على هيئة الفصل في المخالفات المرورية",
]
REVIEW_ACCIDENT_REASONS = [
    "استكمال إجراءات التحقيق في الحادث المروري",
    "استكمال إجراءات تحديد المسؤولية ونسبتها في الحادث",
    "إحضار وثيقة التأمين السارية للمركبة",
    "إحضار تقرير تقدير أضرار المركبة المعتمد",
    "إحضار كفيل حضوري مستوفٍ للشروط النظامية",
    "إحضار كفيل غارم مستوفٍ للشروط النظامية",
    "استلام خطاب الإحالة الرسمي",
    "إنهاء إجراءات الحق الخاص المرتبط بالحادث",
    "تدوين الإفادة النظامية حول واقعة الحادث",
    "إحضار مستند إثبات ملكية العين المتضررة",
    "إحضار تسعيرة إصلاح الأضرار المعتمدة للعين المتضررة",
    "إحضار التقرير الطبي المعتمد",
]
REVIEW_PLATE_STATUS = [
    SELECT_PLACEHOLDER,
    "تحمل لوحات رسمية مطابقة",
    "بدون لوحات",
    "بدون لوحة أمامية",
    "بدون لوحة خلفية",
    "لوحات غير مطابقة للمركبة",
]
REVIEW_WEEKDAYS = [
    SELECT_PLACEHOLDER,
    "الأحد",
    "الاثنين",
    "الثلاثاء",
    "الأربعاء",
    "الخميس",
]
BODY_HOSPITAL_OTHER = "مستشفى آخر (تحديد يدوي)"
BODY_HOSPITALS = [
    SELECT_PLACEHOLDER,
    "مستشفى العارضة العام",
    "مستشفى الملك فهد المركزي بجازان",
    "مستشفى الأمير محمد بن ناصر بجازان",
    "مستشفى أبو عريش العام",
    "مستشفى أحد المسارحة العام",
    "مستشفى العيدابي العام",
    "مستشفى صامطة العام",
    "مستشفى بيش العام",
    BODY_HOSPITAL_OTHER,
]
BODY_DECEASED_ID_TYPES = [
    SELECT_PLACEHOLDER,
    "هوية وطنية",
    "هوية مقيم",
    "هوية زائر",
    "جواز سفر",
    "سجل الأسرة",
    "شهادة ميلاد",
]
BODY_DECEASED_ROLES = [
    SELECT_PLACEHOLDER,
    "قائد مركبة",
    "راكب مرافق",
    "مشاة",
]
BODY_RELEASE_BASIS_INVESTIGATION = "استكمال إجراءات المعاينة والتحقيق المروري الأولي وعدم وجود شبهة جنائية في الحادث"
BODY_RELEASE_BASIS_PROSECUTION = "صدور توجيه النيابة العامة بالموافقة على تسليم الجثمان"
BODY_RELEASE_BASIS = [
    SELECT_PLACEHOLDER,
    BODY_RELEASE_BASIS_INVESTIGATION,
    BODY_RELEASE_BASIS_PROSECUTION,
]
BODY_RELEASE_PURPOSES = [
    SELECT_PLACEHOLDER,
    "استكمال إجراءات الغسل والصلاة والدفن حسب المتبع نظاماً",
    "استكمال إجراءات نقل الجثمان ودفنه خارج المحافظة داخل المملكة وفق التعليمات",
    "استكمال إجراءات ترحيل الجثمان إلى خارج المملكة بالتنسيق مع الجهات المختصة",
]
BODY_RECEIVER_ID_TYPES = [
    SELECT_PLACEHOLDER,
    "هوية وطنية",
    "هوية مقيم",
    "هوية زائر",
    "جواز سفر",
]
BODY_RECEIVER_AGENT = "وكيل شرعي بموجب وكالة رسمية سارية"
BODY_RECEIVER_DELEGATE = "مفوض رسمي بموجب تفويض معتمد"
BODY_RECEIVER_RELATIONS = [
    SELECT_PLACEHOLDER,
    "والد المتوفى",
    "ابن المتوفى البالغ",
    "شقيق المتوفى",
    "زوج المتوفاة",
    "قريب المتوفى (عصبة)",
    BODY_RECEIVER_AGENT,
    BODY_RECEIVER_DELEGATE,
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
    "استكمال إجراءات نقل الجثمان ودفنه في محافظة أو منطقة أخرى داخل المملكة وفق التعليمات": "استكمال إجراءات نقل الجثمان ودفنه خارج المحافظة داخل المملكة وفق التعليمات",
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
    "قائد المركبة المتضررة": "قائد مركبة",
    "مالك المركبة المتضررة": "قائد مركبة",
    "طرف من المشاة": "أحد المشاة",
    "صاحب منزل متضرر": "صاحب سور منزل",
    "صاحب محل تجاري متضرر": "صاحب محل تجاري",
    "صاحب ممتلكات ثابتة متضررة": "جهة ملكية عامة",
    "شاهد عيان": "قائد مركبة",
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


def _plain_choice(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        return format_official_choices(value)
    text = str(value or "").strip()
    if not text or text == SELECT_PLACEHOLDER:
        return ""
    return display_choice(text) or text


def driver_status_text(values: dict | None) -> str:
    values = values or {}
    for key in ("driver_status", "legal_reason", "speaker_role"):
        text = _plain_choice(values.get(key))
        if text:
            if key == "speaker_role" and not any(tok in text for tok in _ABSENT_DRIVER_TOKENS):
                continue
            return text
    seize = _plain_choice(values.get("seize_reason"))
    if seize and any(tok in seize for tok in _ABSENT_DRIVER_TOKENS):
        return seize
    return _plain_choice(values.get("driver_status"))


def driver_is_absent(values: dict | str | None) -> bool:
    if isinstance(values, str):
        blob = values
    else:
        values = values or {}
        blob = " ".join(
            _plain_choice(values.get(key))
            for key in ("driver_status", "party_status", "legal_reason", "seize_reason")
        )
    return any(token in blob for token in _ABSENT_DRIVER_TOKENS)


def absent_driver_fill(values: dict | str | None) -> str:
    blob = values if isinstance(values, str) else driver_status_text(values)
    blob = str(blob or "")
    if any(tok in blob for tok in ("متوقفة دون سائق", "دون سائق", "مركبة متروكة", "متوقفة")):
        return "لا ينطبق (مركبة متوقفة دون سائق)"
    if any(tok in blob for tok in ("هروب", "هارب", "مجهول")):
        return "غير معروف (هروب من الموقع)"
    return "غير متوفر (ضبط المركبة دون قائد)"


def plates_are_absent(status: Any) -> bool:
    text = _plain_choice(status)
    if not text:
        return False
    if "لوحة أمامية" in text or "لوحة خلفية" in text or "بلوحة واحدة" in text:
        return False
    return any(token in text for token in _NO_PLATE_TOKENS)


def plate_text_when_absent(current: Any, *, combined: bool = False) -> str:
    text = str(current or "").strip()
    if (not text) or text in {SELECT_PLACEHOLDER, "-", "....................", NO_PLATE_VALUE}:
        return NO_PLATE_VALUE
    if NO_PLATE_VALUE in text:
        return text
    if combined:
        return f"{text} — {NO_PLATE_VALUE}"
    return NO_PLATE_VALUE


def takmeel_driver_absent(row: dict | None) -> bool:
    row = row or {}
    blob = f"{row.get('gender') or ''} {row.get('nationality') or ''}"
    return "هروب" in blob or "بدون سائق" in blob


def apply_takmeel_accident_row(row: dict | None) -> dict:
    out = dict(row or {})
    blob = f"{out.get('gender') or ''} {out.get('nationality') or ''}"
    if "بدون سائق" in blob:
        out["drivers_count"] = 0
        out["driver_note"] = "لا ينطبق (مركبة متوقفة دون سائق)"
    elif "هروب" in blob:
        out["driver_note"] = "غير معروف (هروب من الموقع)"
    severity = str(out.get("severity") or "")
    if severity == "تلفيات":
        out["injury_note"] = DAMAGE_ONLY_NA
    return out


def sanitize_generated_text(text: Any) -> str:
    raw = str(text or "")
    if not raw:
        return ""
    raw = raw.replace(SELECT_PLACEHOLDER, "")
    raw = raw.replace(MULTISELECT_PLACEHOLDER, "")
    if "['" in raw or '["' in raw:
        raw = raw.replace("['", "").replace("']", "").replace('["', "").replace('"]', "")
    return raw


def party_is_pedestrian(role: Any) -> bool:
    text = _plain_choice(role)
    return any(token in text for token in _PEDESTRIAN_TOKENS)


def party_is_property_owner(role: Any) -> bool:
    text = _plain_choice(role)
    return any(
        token in text
        for token in (
            "صاحب منزل متضرر",
            "صاحب محل تجاري متضرر",
            "صاحب ممتلكات ثابتة متضررة",
            "ممثل جهة حكومية متضررة",
            "مالك سور منزل متضرر",
            "ممثل سور منشأة تجارية متضرر",
            REVIEW_REPRESENTED_PROPERTY,
            "عين متضررة",
            "صاحب سور منزل",
            "صاحب محل تجاري",
            "جهة ملكية عامة",
        )
    )


def party_has_no_vehicle(role: Any) -> bool:
    text = _plain_choice(role)
    return any(token in text for token in NO_VEHICLE_ROLE_TOKENS)


def no_vehicle_fill(role: Any) -> str:
    if party_is_pedestrian(role):
        return PEDESTRIAN_NA
    if party_is_property_owner(role):
        return PROPERTY_OWNER_NA
    return PEDESTRIAN_NA


def wall_waiver_kind(values: dict | None) -> str:
    values = values or {}
    subject = _plain_choice(values.get("waiver_subject"))
    if WALL_HOME_WAIVER in subject or "سور منزل" in subject:
        return "home"
    if WALL_SHOP_WAIVER in subject or "سور تجاري" in subject:
        return "shop"
    for index in range(1, 6):
        role = _plain_choice(values.get(f"p{index}_role"))
        if WALL_HOME_ROLE in role or "سور منزل" in role:
            return "home"
        if WALL_SHOP_ROLE in role or "سور منشأة" in role or "سور تجاري" in role:
            return "shop"
    return ""


def wall_waiving_party_index(values: dict | None) -> int:
    values = values or {}
    for index in range(1, 6):
        role = _plain_choice(values.get(f"p{index}_role"))
        if WALL_HOME_ROLE in role or WALL_SHOP_ROLE in role or "سور منزل" in role or "سور منشأة" in role:
            return index
    if wall_waiver_kind(values):
        return 1
    return 0


def wall_party_has_no_vehicle(values: dict | None, index: int) -> bool:
    values = values or {}
    role = values.get(f"p{index}_role")
    if party_has_no_vehicle(role):
        return True
    return bool(wall_waiver_kind(values)) and index == wall_waiving_party_index(values)


def wall_waiver_missing_fields(values: dict | None) -> list[str]:
    values = values or {}
    kind = wall_waiver_kind(values)
    if not kind:
        return []
    missing: list[str] = []
    if not str(values.get("wall_location") or "").strip():
        missing.append("موقع السور المتضرر (الحي - الشارع - المعلم القريب)")
    if choice_is_unset(values.get("wall_capacity")):
        missing.append("صفة المتنازل النظامية")
    capacity = _plain_choice(values.get("wall_capacity"))
    if ("وكيل" in capacity or "مفوض" in capacity) and not str(values.get("wall_auth_doc") or "").strip():
        missing.append("رقم الوكالة وخطاب التفويض وتاريخه")
    if choice_is_unset(values.get("wall_ownership")):
        missing.append("مستند إثبات الملكية والإشغال")
    if kind == "shop" and not str(values.get("wall_shop_name") or "").strip():
        missing.append("اسم المنشأة التجارية والعقار التجاري")
    if choice_is_unset(values.get("wall_damage")):
        missing.append("وصف التلفيات اللاحقة بالسور")
    if choice_is_unset(values.get("wall_waiver_basis")):
        missing.append("أساس التنازل")
    cause_index = 2 if wall_waiving_party_index(values) == 1 else 1
    if not str(values.get(f"p{cause_index}_vehicle") or "").strip():
        missing.append("نوع المركبة ورقم لوحتها للطرف المتسبب")
    if not str(values.get(f"p{cause_index}_name") or "").strip():
        missing.append("الاسم الرباعي لقائد المركبة المتسببة")
    return missing


def review_case_mode(role: Any, represented: Any = "") -> str:
    role_text = _plain_choice(role)
    represented_text = _plain_choice(represented)
    if role_text in REVIEW_PROPERTY_ROLES:
        return "property"
    if role_text == "مشاة":
        return "pedestrian"
    if role_text in REVIEW_REPRESENTATIVE_ROLES:
        if represented_text == REVIEW_REPRESENTED_PEDESTRIAN:
            return "pedestrian"
        if represented_text == REVIEW_REPRESENTED_PROPERTY:
            return "property"
        if represented_text == REVIEW_REPRESENTED_VEHICLE:
            return "vehicle"
        return "representative_unset"
    return "vehicle"


def speaker_is_non_driver(role: Any) -> bool:
    text = _plain_choice(role)
    return any(token in text for token in _NON_DRIVER_SPEAKER_TOKENS)


def accident_is_single_party(values: dict | None) -> bool:
    values = values or {}
    kind = _plain_choice(values.get("accident_kind"))
    cause = _plain_choice(values.get("fault_cause"))
    if party_is_pedestrian(kind):
        return True
    if "طرف واحد" in kind or "حادث مفرد" in kind:
        return True
    return "لا يوجد طرف آخر" in cause or "حادث مفرد" in cause


def insurance_is_absent(status: Any) -> bool:
    text = _plain_choice(status)
    return "لا يوجد تأمين" in text or "غير مؤمن" in text


def accident_is_damage_only(values: dict | None) -> bool:
    values = values or {}
    result = _plain_choice(values.get("accident_result"))
    statement = _plain_choice(values.get("injury_statement"))
    if result:
        return result == "تلفيات مادية فقط"
    return "تلفيات مادية فقط" in statement and "إصاب" not in statement and "وفاة" not in statement


def bail_is_personal_undertaking(kind: Any) -> bool:
    return "تعهد شخصي" in _plain_choice(kind)


def _rule_matches(rule: dict | None, values: dict) -> bool:
    if not rule:
        return False
    nested = rule.get("all")
    if isinstance(nested, list):
        return bool(nested) and all(_rule_matches(part, values) for part in nested)
    nested_any = rule.get("any")
    if isinstance(nested_any, list):
        return bool(nested_any) and any(_rule_matches(part, values) for part in nested_any)
    source = _plain_choice(values.get(rule.get("key"), ""))
    if "equals" in rule:
        return source.strip() == str(rule.get("equals") or "").strip()
    tokens = rule.get("contains_any") or []
    return any(token in source for token in tokens)


def field_ui_visible(field: dict | None, values: dict | None) -> bool:
    field = field or {}
    values = values or {}
    if _rule_matches(field.get("hide_if") or {}, values):
        return False
    if _rule_matches(field.get("ui_hide_if") or {}, values):
        return False
    rule = field.get("visible_if") or {}
    if rule and not _rule_matches(rule, values):
        return False
    return True


def apply_conditional_form_values(
    form_id: str,
    values: dict | None,
    form_def: dict | None = None,
) -> dict:
    out = dict(values or {})
    form_id = str(form_id or "")
    absent = driver_is_absent(out)
    fill = absent_driver_fill(out) if absent else ""
    plate_status = out.get("vehicle_plate_status") or out.get("bail_plate_status") or out.get("plate_status")
    no_plates = plates_are_absent(plate_status)
    pedestrian = (
        party_has_no_vehicle(out.get("speaker_role"))
        or party_has_no_vehicle(out.get("accident_kind"))
        or party_has_no_vehicle(out.get("reporter_role"))
        or party_has_no_vehicle(out.get("party_role"))
    )
    no_vehicle_role = (
        out.get("speaker_role")
        or out.get("reporter_role")
        or out.get("party_role")
        or out.get("accident_kind")
        or out.get("bail_party_status")
        or ""
    )
    non_driver = speaker_is_non_driver(out.get("speaker_role"))
    single_party = accident_is_single_party(out)
    no_insurance = insurance_is_absent(out.get("insurance_status") or out.get("bail_insurance_status"))
    damage_only = accident_is_damage_only(out)
    personal_bail = bail_is_personal_undertaking(out.get("bail_kind"))

    if form_id == "min_incident" and "لا يوجد طرف" in _plain_choice(out.get("party_status")):
        for key in ("party_name", "party_id", "party_phone"):
            if key in out or _form_has_key(form_def, key):
                out[key] = "لا ينطبق (لا يوجد طرف بشري)"
        absent = False

    if absent and form_id not in _PRESENT_SIGNER_FORMS:
        for key in _DRIVER_IDENTITY_KEYS:
            if key in out or _form_has_key(form_def, key) or key in {
                "party_name",
                "party_id",
                "driver_license_status",
                "driver_id_nat",
                "driver_name",
                "driver_id",
            }:
                out[key] = fill
        if form_id == "abu_arish_impound" or _form_has_key(form_def, "driver_id_nat"):
            out["driver_id_nat"] = fill
        if form_id == "abu_arish_impound" or _form_has_key(form_def, "driver_license_status"):
            out["driver_license_status"] = fill
        out["driver_signature_note"] = ABSENT_DRIVER_SIGNATURE
        if not _plain_choice(out.get("driver_status")):
            out["driver_status"] = fill

    if no_plates:
        combined = form_id in _COMBINED_PLATE_FORMS
        for key in _PLATE_NUMBER_KEYS:
            if key in out or _form_has_key(form_def, key) or key == "plate_no":
                out[key] = plate_text_when_absent(out.get(key), combined=combined or key == "plate_no")
        if "bailed_vehicle" in out or form_id == "decl_accident_bail" or _form_has_key(form_def, "bailed_vehicle"):
            out["bailed_vehicle"] = plate_text_when_absent(out.get("bailed_vehicle"), combined=True)

    wall_kind = wall_waiver_kind(out) if form_id == "decl_settlement" else ""
    if wall_kind:
        wall_index = wall_waiving_party_index(out) or 1
        wall_role = WALL_HOME_ROLE if wall_kind == "home" else WALL_SHOP_ROLE
        role_key = f"p{wall_index}_role"
        if role_key in out or _form_has_key(form_def, role_key) or form_id == "decl_settlement":
            current_role = _plain_choice(out.get(role_key))
            if wall_role not in current_role:
                out[role_key] = wall_role
        if not _plain_choice(out.get("waiver_subject")):
            out["waiver_subject"] = WALL_HOME_WAIVER if wall_kind == "home" else WALL_SHOP_WAIVER

    for index in range(1, 6):
        role_key = f"p{index}_role"
        vehicle_key = f"p{index}_vehicle"
        no_vehicle = party_has_no_vehicle(out.get(role_key)) or (
            form_id == "decl_settlement" and wall_party_has_no_vehicle(out, index)
        )
        if no_vehicle and (vehicle_key in out or _form_has_key(form_def, vehicle_key) or form_id == "decl_settlement"):
            out[vehicle_key] = no_vehicle_fill(out.get(role_key) or (WALL_HOME_ROLE if wall_kind == "home" else WALL_SHOP_ROLE))

    if party_has_no_vehicle(out.get("bail_party_status")) or party_has_no_vehicle(out.get("reporter_role")):
        fill_role = out.get("bail_party_status") if party_has_no_vehicle(out.get("bail_party_status")) else out.get("reporter_role")
        for key in ("bailed_vehicle", "bail_license_status", "bail_plate_status", "bail_insurance_status", "plate_no"):
            if key in out or _form_has_key(form_def, key):
                out[key] = no_vehicle_fill(fill_role)

    if pedestrian or (non_driver and form_id == "decl_statement"):
        vehicle_fill = no_vehicle_fill(no_vehicle_role)
        for key in _VEHICLE_PARTY_KEYS:
            if key in out or _form_has_key(form_def, key):
                if pedestrian or key in {
                    "driver_license_status",
                    "vehicle_plate_status",
                    "insurance_status",
                    "insurance_company",
                    "insurance_policy",
                }:
                    out[key] = vehicle_fill if pedestrian else (out.get(key) or vehicle_fill)
        if non_driver and not pedestrian:
            if choice_is_unset(out.get("driver_license_status")):
                out["driver_license_status"] = "لا ينطبق (المدلي ليس قائد مركبة)"
            if choice_is_unset(out.get("vehicle_plate_status")):
                out["vehicle_plate_status"] = "لا ينطبق (المدلي ليس قائد مركبة)"

    if single_party and ("other_party" in out or _form_has_key(form_def, "other_party") or form_id == "decl_fault"):
        out["other_party"] = SINGLE_PARTY_NA

    if no_insurance:
        for key in _INSURANCE_DETAIL_KEYS:
            out[key] = NO_INSURANCE_NA

    if damage_only:
        for key in _INJURY_DETAIL_KEYS:
            out[key] = DAMAGE_ONLY_NA

    if personal_bail:
        for key in _GUARANTOR_KEYS:
            out[key] = PERSONAL_UNDERTAKING_NA

    if form_id == "decl_hit_run":
        role_now = out.get("reporter_role")
        if party_has_no_vehicle(role_now):
            fill_nv = HIT_RUN_NO_VEHICLE_NA
            for key in (
                "vehicle_type",
                "plate_no",
                "vehicle_color",
                "vehicle_model",
                "vehicle_plate_status",
            ):
                out[key] = fill_nv
            pedestrian_now = party_is_pedestrian(role_now) or "مشاة" in _plain_choice(role_now)
            if pedestrian_now:
                out["property_desc"] = fill_nv
            elif not str(out.get("impact_spot") or "").strip():
                out["impact_spot"] = fill_nv
        elif not str(out.get("property_desc") or "").strip():
            out["property_desc"] = "لا ينطبق (الطرف المتضرر قائد مركبة)"

    return out


def _form_has_key(form_def: dict | None, key: str) -> bool:
    for field in (form_def or {}).get("fields") or []:
        if str(field.get("key") or "") == key:
            return True
    return False


def annotate_conditional_fields(form_id: str, fields: list[dict] | None) -> list[dict]:
    fields = list(fields or [])
    keys = {str(field.get("key") or "") for field in fields}
    absent_rule = {
        "any": [
            {"key": "driver_status", "contains_any": [
                "ضبط المركبة دون قائد",
                "هروب القائد قبل الضبط",
                "هروب القائد من موقع الضبط",
                "مركبة متوقفة دون سائق",
                "طرف هارب أو مجهول",
            ]},
            {"key": "party_status", "contains_any": ["هارب", "مجهول", "غير متواجد", "لا يوجد طرف"]},
            {"key": "legal_reason", "contains_any": ["متروكة", "وفاة قائد"]},
            {"key": "seize_reason", "contains_any": [
                "السائق هارب من موقع الضبط",
                "السائق غير متواجد وقت الضبط",
            ]},
        ]
    }
    for field in fields:
        key = str(field.get("key") or "")
        if field.get("ui_hide_if"):
            continue
        if form_id in _DRIVER_ABSENCE_FORMS and key in {
            "party_name", "party_id", "party_phone", "driver_name", "driver_id",
            "driver_id_nat", "driver_phone", "driver_license_status",
        }:
            field["ui_hide_if"] = absent_rule
        if key in {"insurance_company", "insurance_policy", "bail_insurance_company", "bail_insurance_policy"}:
            field["ui_hide_if"] = {"any": [
                {"key": "insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
                {"key": "bail_insurance_status", "contains_any": ["لا يوجد تأمين", "غير مؤمن"]},
            ]}
        if key in {"hospital_name", "medical_report", "injury_detail"} and "accident_result" in keys:
            field["ui_hide_if"] = {"key": "accident_result", "contains_any": ["تلفيات مادية فقط"]}
        if key in {"guarantor_name", "guarantor_id", "guarantor_phone_rel", "guarantor_work_addr"}:
            field["ui_hide_if"] = {"key": "bail_kind", "contains_any": ["تعهد شخصي"]}
        if key in {"bailed_vehicle", "bail_license_status", "bail_plate_status", "bail_insurance_status"}:
            field["ui_hide_if"] = {"key": "bail_party_status", "contains_any": list(NO_VEHICLE_ROLE_TOKENS)}
    return fields


def required_choice_errors(fields: list[dict] | None, values: dict | None, form_id: str = "") -> list[str]:
    values = values or {}
    filled = apply_conditional_form_values(form_id, values)
    errors: list[str] = []
    for field in fields or []:
        if not field.get("require_choice"):
            continue
        key = str(field.get("key") or "")
        if not key:
            continue
        if not field_ui_visible(field, filled):
            continue
        if driver_is_absent(filled) and key in {"driver_license_status", "bail_license_status"}:
            continue
        if (
            party_has_no_vehicle(filled.get("speaker_role"))
            or party_has_no_vehicle(filled.get("accident_kind"))
            or party_has_no_vehicle(filled.get("reporter_role"))
            or party_has_no_vehicle(filled.get("party_role"))
        ) and key in {
            "driver_license_status",
            "vehicle_plate_status",
            "insurance_status",
        }:
            continue
        if speaker_is_non_driver(filled.get("speaker_role")) and key in {
            "driver_license_status",
            "vehicle_plate_status",
        }:
            continue
        if party_has_no_vehicle(filled.get("bail_party_status")) and key in {
            "bail_license_status",
            "bail_plate_status",
            "bail_insurance_status",
        }:
            continue
        if plates_are_absent(filled.get("vehicle_plate_status") or filled.get("bail_plate_status")) and key in {
            "plate_no",
            "vehicle_plate_type",
        }:
            continue
        if choice_is_unset(filled.get(key)):
            errors.append(str(field.get("label") or key))
    return errors


def build_sair_seizure_narrative(
    *,
    location: str,
    cat: str,
    veh_desc: str,
    plate_status: str,
    plate_no: str,
    license_status: str,
    driver_status: str,
    driver_name: str,
    reasons: Any,
    tow_info: str,
    yard: str,
) -> str:
    rsn_joined = format_official_choices(reasons) or "لم يُحدد سبب قبض نظامي بعد"
    plate_shown = plate_status if plate_status and plate_status != SELECT_PLACEHOLDER else "غير محددة"
    plate_no_shown = NO_PLATE_VALUE if plates_are_absent(plate_status) else (plate_no or "غير مدخل")
    absent = driver_is_absent(driver_status)
    license_shown = (
        absent_driver_fill(driver_status)
        if absent
        else (license_status if license_status and license_status != SELECT_PLACEHOLDER else "غير محددة")
    )
    vehicle_bit = f"{cat}" + (f" - {veh_desc}" if str(veh_desc or "").strip() else "")
    if absent:
        action = (
            f"تم رصد المركبة ({vehicle_bit}) وضبطها وسحبها دون قائد متواجد وقت الضبط"
        )
        driver_bit = f"حالة القائد ({driver_status}) وبيانات القائد ({absent_driver_fill(driver_status)})"
    else:
        driver_label = driver_name.strip() if str(driver_name or "").strip() else "القائد المضبوط في الموقع"
        action = f"تم رصد وضبط المركبة ({vehicle_bit}) وقائدها ({driver_label})"
        driver_bit = f"حالة القائد ({driver_status}) وحالة رخصة القيادة ({license_shown})"
    return (
        f"أثناء قيام دورية السير بمهامها الميدانية في ({location}) {action}. "
        f"حالة اللوحة ({plate_shown}) ورقم اللوحة ({plate_no_shown}). "
        f"{driver_bit}. "
        f"أسباب القبض والحجز النظامي: ({rsn_joined}). "
        f"وجرى السحب عبر ({tow_info}) لإيداع المركبة في ({yard}) وفق النظام."
    )


_PLATE_ART4 = (
    "المادة الرابعة من نظام المرور والتي تنص على: "
    "«يجب أن تحمل كل مركبة – فيما عدا الدراجة الآلية والمقطورة ونصف المقطورة – لوحتين ظاهرتين مقروءتين، "
    "توضحان رقم تسجيلها، تكون إحداهما في مقدمة المركبة، والأخرى في مؤخرتها، ولا يجوز سير المركبة دونهما»."
)
_PLATE_TABLE6 = (
    "مخالفة مدرجة ضمن جدول المخالفات رقم (6) الملحق بنظام المرور، الموجبة لحجز المركبة حتى إزالة المخالفة."
)
_PLATE_TABLE5 = "مخالفة مدرجة ضمن جدول المخالفات رقم (5) الملحق بنظام المرور."
_PLATE_TABLE7 = (
    "مخالفة مدرجة ضمن جدول المخالفات رقم (7) الملحق بنظام المرور، الموجبة لحجز المركبة حتى إزالة المخالفة."
)
_DRIVE_LIC_ART32 = (
    "المادة الثانية والثلاثون من نظام المرور والتي تنص على: "
    "«يحظر على أي شخص قيادة أي مركبة قبل الحصول على رخصة القيادة اللازمة وفقاً لأحكام هذا النظام ولائحته»، "
    "والمعاقب عليها وفق جداول المخالفات الملحقة بالمادة الثامنة والستين من نظام المرور."
)
_REG_LIC_ART11 = (
    "المادة الحادية عشرة من نظام المرور ولائحته التنفيذية المتعلقة بحمل وإبراز رخصة سير المركبة سارية المفعول، "
    "وجداول المخالفات الملحقة بالمادة الثامنة والستين من نظام المرور."
)
_TAFHEET_ART69 = (
    "المادة التاسعة والستون من نظام المرور والتي تنص على اعتبار التفحيط مخالفة مرورية يُعاقب مرتكبها "
    "بحجز المركبة والغرامة المالية المقررة نظاماً، مع تشديد العقوبة والإحالة للمحكمة المختصة عند التكرار."
)
_SAFETY_ART74 = (
    "المادة الرابعة والسبعون من نظام المرور والتي تنص على الإجراءات النظامية المقررة تجاه المخالفات "
    "التي تعرض السلامة العامة للخطر."
)

_PLATE_TABLE6_REASONS = (
    "قيادة مركبة بدون لوحات",
    "قيادة مركبة بدون لوحة خلفية",
    "طمس معالم لوحة المركبة",
    "إخفاء لوحة المركبة",
    "نزع لوحة المركبة",
)
_PLATE_TABLE5_REASONS = ("قيادة مركبة بدون لوحة أمامية",)
_PLATE_TABLE7_REASONS = ("تركيب لوحات لا تخص المركبة",)
_DRIVE_LICENSE_REASONS = (
    "قيادة مركبة بدون الحصول على رخصة قيادة",
    "قيادة مركبة برخصة قيادة منتهية",
    "قيادة مركبة برخصة لا تتناسب مع نوع المركبة",
    "عدم حمل رخصة القيادة أثناء القيادة",
)
_REG_LICENSE_REASONS = (
    "عدم حمل رخصة السير",
    "قيادة مركبة برخصة سير منتهية",
)
_SERIOUS_SAFETY_REASONS = (
    "عكس اتجاه السير",
    "قطع الإشارة الضوئية الحمراء",
    "عدم التوقف للدورية الرسمية عند التوجيه بذلك",
    "الهروب من نقطة الضبط المروري",
    "تجاوز السرعة النظامية بما يعرض السلامة العامة للخطر",
)


def build_sair_legal_basis(reasons: Any) -> str:
    """يبني بند السند النظامي من نظام المرور بحسب أسباب القبض، بلا تكرار للمادة الواحدة."""
    items = as_choice_list(reasons)
    if not items:
        return ""
    chosen = set(items)
    blocks: list[str] = []

    plate_table6 = [r for r in _PLATE_TABLE6_REASONS if r in chosen]
    plate_table5 = [r for r in _PLATE_TABLE5_REASONS if r in chosen]
    plate_table7 = [r for r in _PLATE_TABLE7_REASONS if r in chosen]
    if plate_table6 or plate_table5 or plate_table7:
        blocks.append(_PLATE_ART4)
        if plate_table6:
            blocks.append("التكييف الجزائي لمخالفة اللوحات المرصودة: " + _PLATE_TABLE6)
        if plate_table5:
            blocks.append("التكييف الجزائي لقيادة المركبة بدون لوحة أمامية: " + _PLATE_TABLE5)
        if plate_table7:
            blocks.append("التكييف الجزائي لتركيب لوحات لا تخص المركبة: " + _PLATE_TABLE7)

    if any(r in chosen for r in _DRIVE_LICENSE_REASONS):
        blocks.append(_DRIVE_LIC_ART32)
    if any(r in chosen for r in _REG_LICENSE_REASONS):
        blocks.append(_REG_LIC_ART11)
    if "ممارسة التفحيط" in chosen:
        blocks.append(_TAFHEET_ART69)

    serious = any(r in chosen for r in _SERIOUS_SAFETY_REASONS)
    abnormal = "الاشتباه بالقيادة في حالة غير طبيعية" in chosen
    if serious or abnormal:
        art68_bits = ["المادة الثامنة والستون من نظام المرور"]
        if serious:
            art68_bits.append("جدول المخالفات رقم (6) الملحق بالنظام")
        if abnormal:
            art68_bits.append(
                "جدول المخالفات رقم (7) الملحق بالنظام بشأن قيادة المركبة تحت تأثير مسكر أو مخدر "
                "أو عقاقير محذر من القيادة تحت تأثيرها، وما يوجبه النظام من ضبط وإحالة لجهة الاختصاص"
            )
        blocks.append("، ".join(art68_bits) + ".")
    if serious:
        blocks.append(_SAFETY_ART74)

    if not blocks:
        return ""
    return "السند النظامي:\n" + "\n".join(blocks)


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
