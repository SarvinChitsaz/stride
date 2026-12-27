<div dir="rtl">

# گزارش آزمون CR-1: اولویت وظایف

نسخه مورد آزمون: 1.1.0، ساختار پایگاه داده شماره 3

## نتیجه اجرا

| مجموعه آزمون | نتیجه | فایل نتیجه |
|---|---|---|
| آزمون های واحد، API و رگرسیون | 235 موفق، بدون خطا، پوشش کد 99 درصد | `test-reports/cr1-unit-and-api-tests.txt` |
| آزمون های مرورگری | 34 موفق، بدون خطا | `test-reports/cr1-browser-tests.txt` |
| آزمون ورودی تصادفی | 3000 درخواست، بدون خطای سرور | `test-reports/cr1-fuzz.txt` |

مجموع آزمون ها از 236 در نسخه 1.0.0 به 269 در نسخه 1.1.0 رسید. در آزمون های قبلی فقط چهار مورد به روز شد که در تحلیل تاثیر مشخص شده بود: شماره ساختار 3 و فیلد جدید `priority`.

## پوشش معیارهای پذیرش

| معیار | آزمون ها |
|---|---|
| AC-1 سطح های مجاز | `test_cr1_ac1_*` در آزمون های اعتبارسنجی، API و پایگاه داده |
| AC-2 پیش فرض Medium | `test_cr1_ac2_*` |
| AC-3 انتخاب هنگام ثبت | `test_cr1_ac3_ac5_priority_is_chosen_in_the_form_and_shown_in_the_list` |
| AC-4 تغییر هنگام ویرایش | `test_cr1_ac4_changing_priority_keeps_the_other_fields` و `test_cr1_ac4_ac6_priority_is_edited_and_kept_after_reload` |
| AC-5 نمایش در فهرست | `test_cr1_ac3_ac5_*` و `test_cr1_ac5_priority_is_visible_on_a_phone_screen` |
| AC-6 ماندگاری | `test_cr1_ac6_priority_survives_app_restart` |
| AC-7 حفظ داده در ارتقا | `test_cr1_ac7_v1_0_0_database_is_upgraded_and_old_tasks_become_medium` |
| AC-8 قابلیت های قبلی | همه آزمون های نسخه 1.0.0 |

مهاجرت یک بار هم با خود برنامه بررسی شد: پایگاه داده با نسخه 1.0.0 ساخته شد، نسخه 1.1.0 آن را باز کرد، هر سه وظیفه بدون تغییر ماندند و اولویت Medium گرفتند.

## مشکل پیدا شده هنگام آزمون

با اضافه شدن ستون اولویت، در پنجره 1200 پیکسلی و با پنل جزئیات باز، ستون نام وظیفه دیده نمی شد. اکنون وقتی جای جدول کم است، ستون های Created و ID پنهان می شوند. آزمون `test_cr1_task_names_stay_readable_next_to_the_open_details_panel` این حالت را بررسی می کند.

</div>
