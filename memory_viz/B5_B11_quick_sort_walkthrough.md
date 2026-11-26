# חלק ב' (שלבים ב.5–ב.6 ו-ב.9–ב.11): ניתוח מצביעים, הרצה ידנית וסקירת קוד עבור `bus_quick_sort`

מסמך זה מתבסס ישירות על המימוש המקורי והלא-משונה בקבצים:
- `bus_sort/c/sort_bus_lines.h`
- `bus_sort/c/sort_bus_lines.c` (הפונקציות `compare_lines`, `swap_lines`, `partition`, ו-`bus_quick_sort`)

---

## שלב ב.5 – מיפוי הקוד והמצביעים ב-`bus_quick_sort` ו-`partition`

בקוד שלכם (`bus_sort/c/sort_bus_lines.c`), מיון מהיר (Lomuto partition scheme) ממומש כך:

```c
BusLine *partition (BusLine *start, BusLine *end, SortType sort_type)
{
    BusLine *next_slot = start;  // where the next not-larger element goes
    for (BusLine *line = start; line < end; line++)
    {
        const BusLine *result = compare_lines(line, end, sort_type);
        if (result != line)
        {
            swap_lines(line, next_slot);
            next_slot++;
        }
    }

    swap_lines(next_slot, end);
    return next_slot;
}

void bus_quick_sort (BusLine *start, BusLine *end, SortType sort_type)
{
    if (start >= end)
    {
        return;
    }
    BusLine *pivot = partition(start, end, sort_type);
    if (pivot > start)
    {
        bus_quick_sort(start, pivot - 1, sort_type);
    }
    bus_quick_sort(pivot + 1, end, sort_type);
}
```

### תפקיד כל מצביע בזיכרון
1. **`start` (`BusLine *`)**: מצביע לאיבר הראשון של תת־המערך הנוכחי (`&arr[lo]`). בקריאות רקורסיביות לצד ימין `start` יכול להיות גם `pivot + 1` (ואם `pivot == end`, אז `start == arr_end + 1`, כלומר one-past-last — מותר להשוות `start >= end`, אסור לבצע dereference!).
2. **`end` (`BusLine *`)**: מצביע **לאיבר האחרון בתת־המערך** (`&arr[hi]`, טווח סגור `[start, end]`). בנוסף, ב-`partition`, האיבר בכתובת `end` משמש **כאיבר הציר (pivot)** של החלוקה, ולכן `compare_lines(line, end, sort_type)` מבצע dereference ישיר ל-`end`.
3. **`next_slot` (`BusLine *`)** בתוך `partition`: מצביע הגבול בין איברים שקטנים או שווים ל-pivot לאיברים שגדולים ממנו. מתחיל ב-`start` (שמירה נקייה מ-UB של מצביע לפני תחילת המערך כפי שהיה בגישות `start - 1`). בכל שלב מתקיים:
   - `[start, next_slot)` מכיל איברים עם ערך `<=` לערך הציר.
   - `[next_slot, line)` מכיל איברים עם ערך `>` מערך הציר.
4. **`line` (`BusLine *`)** בתוך `partition`: מצביע הסריקה של הלולאה, רץ מ-`start` עד `end - 1` (`line < end`), ומתקדם ב-`line++` בקפיצות של `sizeof(BusLine)` (`36` בתים = `0x24`).
5. **`pivot` (`BusLine *`)** בתוך `bus_quick_sort`: המצביע שמחזירה `partition` — המיקום הסופי של איבר הציר לאחר שהועבר מ-`end` ל-`next_slot`.
   - שמאל: נבדק `if (pivot > start)` כדי לא לחשב `pivot - 1` אם `pivot == start` (מניעת UB של מצביע לפני תחילת המערך).
   - ימין: נקרא עם `pivot + 1` ו-`end`.

---

## שלב ב.6 – דוגמה קטנה בזיכרון והרצה ידנית (`DISTANCE`)

נשתמש במערך בן 4 איברים (לכל איבר `sizeof(BusLine) = 36` בתים = `0x24`), החל מכתובת מדומה `0x1000`:

| אינדקס | כתובת מדומה | `name` | `distance` | `duration` | `frequency` |
|---|---|---|---|---|---|
| `[0]` | `0x1000` | `"Dan"` | `30` | `25` | `10` |
| `[1]` | `0x1024` | `"Alice"` | `10` | `15` | `20` |
| `[2]` | `0x1048` | `"Bob"` | `40` | `35` | `5` |
| `[3]` | `0x106C` | `"Charlie"` | `20` | `30` | `8` |

### הרצה ידנית של תנועת המצביעים (מיון לפי `DISTANCE`)

#### קריאה 1 (עומק 0): `bus_quick_sort(start=0x1000, end=0x106C, DISTANCE)`
* `partition`: הציר הוא `end = 0x106C` (`"Charlie"`, `dist=20`). `next_slot = 0x1000`.
  1. `line = 0x1000` (`"Dan"`, `30`): `compare_lines(0x1000, 0x106C)` מחזיר `0x1000` (`result == line`). ללא החלפה. `next_slot` נשאר `0x1000`.
  2. `line = 0x1024` (`"Alice"`, `10`): `compare_lines(0x1024, 0x106C)` מחזיר `0x106C` (`result != line`). מחליף `0x1024 <-> 0x1000`, ומקדם `next_slot` ל-`0x1024`.
     מצב המערך: `["Alice"(10), "Dan"(30), "Bob"(40), "Charlie"(20)]`.
  3. `line = 0x1048` (`"Bob"`, `40`): `compare_lines(0x1048, 0x106C)` מחזיר `0x1048` (`result == line`). ללא החלפה. `next_slot` נשאר `0x1024`.
* סיום לולאה (`line == end`): `swap_lines(next_slot=0x1024, end=0x106C)`.
  מצב המערך: `["Alice"(10), "Charlie"(20), "Bob"(40), "Dan"(30)]`.
  מחזיר `pivot = 0x1024` (`"Charlie"`, `dist=20`).

#### קריאה 2 (עומק 1, תת־עץ שמאלי): `pivot (0x1024) > start (0x1000)` -> `bus_quick_sort(0x1000, 0x1000)`
* `start >= end` (`0x1000 >= 0x1000`) -> מקרה בסיס, חזרה מיידית.

#### קריאה 3 (עומק 1, תת־עץ ימני): `bus_quick_sort(start=0x1048, end=0x106C, DISTANCE)`
* `partition`: הציר הוא `end = 0x106C` (`"Dan"`, `dist=30`). `next_slot = 0x1048`.
  1. `line = 0x1048` (`"Bob"`, `40`): `compare_lines(0x1048, 0x106C)` מחזיר `0x1048` (`result == line`). ללא החלפה. `next_slot` נשאר `0x1048`.
* סיום לולאה: `swap_lines(next_slot=0x1048, end=0x106C)`.
  מצב המערך: `["Alice"(10), "Charlie"(20), "Dan"(30), "Bob"(40)]`.
  מחזיר `pivot = 0x1048` (`"Dan"`, `dist=30`).

#### שמאל וימין אחרי קריאה 3
* שמאל: `pivot > start` (`0x1048 > 0x1048`) הוא **שקר** -> מדלגים בבטחה (לא נוצר `pivot - 1`).
* קריאה 4 (עומק 2, ימין): `bus_quick_sort(start=0x106C, end=0x106C)` -> `start >= end`, מקרה בסיס וחזרה.
* **תוצאה סופית**: `["Alice"(10), "Charlie"(20), "Dan"(30), "Bob"(40)]`.

---

## שלבים ב.9–ב.11 – סקירת קוד, בעיות אבטחה/UB פוטנציאליות, שיפורים וחקר תוצרים

### 1. סקירת הקוד הקיים (`bus_sort/c/`) — ללא שינוי בו
נקודות חוזק בקוד הקיים:
* `partition` מתחיל ב-`next_slot = start` (במקום `start - 1`), ו-`bus_quick_sort` בודק `if (pivot > start)` לפני `pivot - 1` — כך נמנעת יצירת מצביע מחוץ לגבולות לפני אינדקס `0`.
* `main.c` מאמת קלט לפני העברתו למיון, ו-`bus_sort_module.py` מגביל אורך (`MAX_LINES = 10000`) ומאמת layout של `BusLine`.

ממצאי אבטחה / Edge-cases שכדאי להכיר בקוד ה-C המקורי (במידה ויופעל ישירות כספרייה ללא מעטפת הפייתון):
1. **היעדר בדיקת `NULL` ב-`bus_quick_sort` ובחלק מ-`bus_bubble_sort`**:
   * ב-`bus_quick_sort`, התנאי `if (start >= end)` אינו בודק `start == NULL || end == NULL`. קריאה ישירה עם מצביע `NULL` אחד ולא־`NULL` שני עלולה להוביל ל-UB בהשוואת מצביעים או ל-dereference של `NULL` ב-`partition`.
   * ב-`bus_bubble_sort`, נבדק `start == NULL || end < start`, אך לא נבדק במפורש `end == NULL`.
2. **היעדר ברירת מחדל מפורשת ל-`SortType` לא חוקי ב-`compare_lines`**:
   * אם יועבר ערך enum שגוי (כגון `(SortType)99`), `metric_1` ו-`metric_2` יישארו `0` והפונקציה תחזיר `NULL` בשקט במקום להתריע.
3. **סיכון לעומק רקורסיה `O(n)` (Stack Overflow) ב-`bus_quick_sort`**:
   * מכיוון ש-`partition` תמיד בוחר את `end` כ-pivot, קלט שכבר ממוין או בעל ערכים זהים יוצר עץ רקורסיה בעומק `n`. במעטפת הפייתון הוגדר `MAX_LINES = 10000`, אך ב-`main.c` מותר עד `MAX_LINE_COUNT = 100000`.
4. **החלפה עצמית (`self-swap`) מיותרת ב-`partition`**:
   * כאשר `result != line` ומתקיים `line == next_slot`, נקראת `swap_lines(line, next_slot)` על אותו תא עצמו. זה בטוח ב-C (כי `const BusLine tmp = *line1;`), אך מוסיף העתקה מיותרת של 36 בתים.

### 2. סקירת הקוד החדש (`memory_viz/`) ואימות נכונות הזיכרון (מענה לסיכון בעמוד 13)
כדי להימנע מפרשנות שגויה של מצביעים ומבני זיכרון:
* **בסיס כתובות עקבי לאורך הרקורסיה**: ב-`quick_sort_viz.c`, חישוב `fake_addr(arr_base, ptr)` מתבסס תמיד על תחילת המערך הכולל (`arr_base`) ולא על `start` של תת־המערך הנוכחי. כך התאים שומרים על כתובות זהות (`0x1000`, `0x1024`, `0x1048`, `0x106C`) בכל עומקי הרקורסיה.
* **הגנה מפני dereference של `one-past-end`**: כאשר `pivot == end`, הקריאה הימנית מעבירה `start = pivot + 1` המצביע אל `arr_end + 1`. הוויזואליזציה בודקת `ptr >= arr_base && ptr <= arr_end` לפני כל הדפסת שם/שדות ומדפיסה במפורש `(one-past-end, do not dereference)` במקום לקרוא מעבר לגבול המערך.
* **אבטחת קלט ב-CLI של הוויזואליזציה**: בקליטת קלטים מותאמים אישית ב-`quick_sort_viz.c` נבדקים אורך מחרוזת (`< NAME_LEN`), המרת מספרים בטוחה עם `strtol` (ללא `atoi`), טווח מצביעים מלא, וולידציה של `SortType`.
* **אימות אוטומטי מול ה-C המקורי**: `test_quick_viz.py` מקמפל את `bus_sort/c/sort_bus_lines.c` המקורי (ללא שינוי) ומשווה את סדר האיברים המתקבל בכל שלושת מצבי המיון (`DISTANCE`, `DURATION`, `FREQUENCY`), כולל ערכים כפולים וקלטי קצה.

### 3. מבנה הקבצים בתיקיית `memory_viz/`
* `B1_B3_bubble_sort_walkthrough.md` — מדריך ומעקב ידני לשלבים ב.1–ב.3 (`bus_bubble_sort`).
* `bubble_sort_viz.c` — כלי ויזואליזציה חיצוני ל-`bus_bubble_sort` (שלב ב.4).
* `test_bubble_viz.py` — בדיקות `pytest` לוויזואליזציית מיון בועות.
* `B5_B11_quick_sort_walkthrough.md` — מסמך זה (שלבים ב.5–ב.6 ו-ב.9–ב.11).
* `quick_sort_viz.c` — כלי ויזואליזציה חיצוני ל-`bus_quick_sort` ו-`partition` (שלב ב.7).
* `test_quick_viz.py` — בדיקות `pytest` לוויזואליזציית מיון מהיר ועקביות כתובות (שלב ב.8).
* `Makefile` — בנייה קפדנית (`-std=c99 -O2 -Wall -Wextra -Wpedantic -Werror`), הרצה ובדיקות עבור שני הכלים.
