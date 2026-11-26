# חלק ב' (שלבים ב.1–ב.3): ניתוח מצביעים והדמיית זיכרון עבור `bus_bubble_sort`

מסמך זה מתבסס ישירות על המימוש המקורי והלא-משונה בקבצים:
- `bus_sort/c/sort_bus_lines.h`
- `bus_sort/c/sort_bus_lines.c` (הפונקציות `bus_bubble_sort` ו-`swap_lines`)

---

## שלב ב.1 – משמעות המצביעים ואריתמטיקת מצביעים ב-`bus_bubble_sort`

בקוד שלכם (`bus_sort/c/sort_bus_lines.c`), מיון הבועות ממומש כך:

```c
void bus_bubble_sort (BusLine *start, BusLine *end)
{
    if (start == NULL || end < start)
    {
        return;
    }
    size_t length = end - start + 1;
    for (size_t i = 0; i + 1 < length; i++)
    {
        for (BusLine *j = start; j < end - i; j++)
        {
            if (strcmp(j->name, (j + 1)->name) > 0)
            {
                swap_lines(j, j + 1);
            }
        }
    }
}
```

### הבדל מפתח שכדאי לשים לב אליו בקוד שלכם
בניגוד לדוגמה הכללית בחוברת (שבה `end` מצביע *אחרי* האיבר האחרון ו-`i` הוא מצביע), במימוש שלכם:
1. **`start` (`BusLine *`)**: מצביע לאיבר הראשון במערך (`&arr[0]`).
2. **`end` (`BusLine *`)**: מצביע **לאיבר האחרון במערך עצמו** (`&arr[length - 1]`), כלומר הטווח הוא סגור `[start, end]` (inclusive). לכן מותר לבצע dereference ל-`end`, ומכאן הנוסחה `length = end - start + 1` (הפרש מצביעים בשפת C מחזיר מספר איברים מטיפוס `ptrdiff_t`, לא מספר בתים).
3. **`i` (`size_t`) והגבול `end - i` (`BusLine *`)**: בקוד שלכם `i` אינו מצביע אלא מונה אינטראקציות של הלולאה החיצונית (`0 <= i < length - 1`), שסופר כמה איברים כבר "בעבעו" וננעלו בסוף המערך. גבול המצביעים של כל מעבר הוא הביטוי **`end - i`** (`BusLine *`), המצביע לאיבר האחרון שעדיין משתתף בהשוואות באותו מעבר.
4. **`j` (`BusLine *`)**: מצביע הסריקה של הלולאה הפנימית. מתחיל ב-`start`, מתקדם בכל איטרציה ב-`j++` (קפיצה של `sizeof(BusLine)` בתים קדימה), וממשיך כל עוד `j < end - i`. הוא מייצג את האיבר השמאלי בזוג הסמוך הנבדק.
5. **`j + 1` (`BusLine *`)**: תוצאת אריתמטיקת מצביעים המצביעה לאיבר הסמוך מימין ל-`j` (בכתובת גבוהה יותר ב-`sizeof(BusLine)` בתים). מכיוון שתנאי הלולאה הוא `j < end - i` (ולכל היותר `end - i == end`), מובטח ש-`j + 1 <= end`, ולכן הגישה `(j + 1)->name` היא תמיד בתוך גבולות המערך.

---

## שלב ב.2 – דוגמה קטנה בזיכרון (`["Dan", "Alice", "Charlie"]`)

המבנה `BusLine` ב-`sort_bus_lines.h` מוגדר כך:

```c
#define NAME_LEN 21

typedef struct BusLine
{
    char name[NAME_LEN];
    int distance, duration, frequency;
} BusLine;
```

פריסת הזיכרון המדויקת של `BusLine` (בארכיטקטורה סטנדרטית עם יישור של 4 בתים ל-`int`):
- `name`: offset `0`, גודל `21` בתים (`0..20`)
- ריפוד (padding) ליישור `int`: `3` בתים (`21..23`)
- `distance`: offset `24`, גודל `4` בתים
- `duration`: offset `28`, גודל `4` בתים
- `frequency`: offset `32`, גודל `4` בתים
- **סה"כ `sizeof(BusLine)` = `36` בתים (`0x24` בהקסדצימלי)**

ניקח מערך לדוגמה בכתובת בסיס מדומה `0x1000`:

| אינדקס | כתובת מדומה | `name` | `distance` | `duration` | `frequency` | מצביעים התחלתיים |
|---|---|---|---|---|---|---|
| `[0]` | `0x1000` | `"Dan"` | `12` | `25` | `10` | `start` |
| `[1]` | `0x1024` | `"Alice"` | `7` | `15` | `20` | — |
| `[2]` | `0x1048` | `"Charlie"` | `20` | `30` | `5` | `end` (inclusive) |

### מדוע `j + 1` מצביע לאובייקט `BusLine` הבא ולא לבית הבא?
בשפת C, אריתמטיקת מצביעים היא **יחסית לגודל הטיפוס המוצבע (`sizeof(*j)`)**:
כאשר `j` הוא מטיפוס `BusLine *`, הביטוי `j + 1` מחשב בזיכרון:

$$
\text{address}(j + 1) = \text{address}(j) + 1 \times \text{sizeof}(\text{BusLine}) = \text{address}(j) + 36 = \text{address}(j) + \text{0x24}
$$

לו היה מצביע לבית הבא בלבד (`0x1001`), הוא היה מצביע לאמצע השדה `name` של האיבר הראשון (לתו `'a'` של `"Dan"`) ולא לתחילת האיבר הבא במערך.

---

## שלב ב.3 – הרצה ידנית בטקסט ודיאגרמת זיכרון ל-`swap_lines`

### טבלת מעקב ידנית על `["Dan", "Alice", "Charlie"]`
אורך המערך הוא `length = (end - start) + 1 = 3`.
הלולאה החיצונית רצה עבור `i = 0` ו-`i = 1` (כי ב-`i = 2` מתקיים `2 + 1 < 3` -> `false`).

| שלב | `i` | `end - i` | `j` | `j + 1` | השמות המושווים (`j->name`, `(j+1)->name`) | `strcmp > 0`? (החלפה?) | מצב המערך לאחר השלב |
|---|---|---|---|---|---|---|---|
| 1 | `0` | `0x1048` | `0x1000` | `0x1024` | `"Dan"`, `"Alice"` | כן (`'D' > 'A'`) -> `swap_lines` | `["Alice", "Dan", "Charlie"]` |
| 2 | `0` | `0x1048` | `0x1024` | `0x1048` | `"Dan"`, `"Charlie"` | כן (`'D' > 'C'`) -> `swap_lines` | `["Alice", "Charlie", "Dan"]` |
| 3 | `1` | `0x1024` | `0x1000` | `0x1024` | `"Alice"`, `"Charlie"` | לא (`'A' < 'C'`) -> ללא החלפה | `["Alice", "Charlie", "Dan"]` |

### דיאגרמת זיכרון לרגע הקריאה ל-`swap_lines(j, j + 1)` (שלב 1)

* **אילו שני תאי `BusLine` מתחלפים?**
  תא `[0]` בכתובת `0x1000` (כרגע `"Dan"`) ותא `[1]` בכתובת `0x1024` (כרגע `"Alice"`).
* **איך `swap_lines(line1, line2)` פועלת?**
  מעתיקה את מלוא 36 הבתים של `*line1` למשתנה זמני `tmp`, מעתיקה את `*line2` אל `*line1`, ומעתיקה את `tmp` אל `*line2` (הכתובות `0x1000` ו-`0x1024` נשארות במקומן — התוכן בתוך התאים הוא שמתחלף).

**לפני `swap_lines(j, j + 1)`:**

```text
  0x1000 [0]: { name: "Dan",     dist: 12, dur: 25, freq: 10 }   <-- start, j (line1)
  0x1024 [1]: { name: "Alice",   dist:  7, dur: 15, freq: 20 }   <-- j + 1    (line2)
  0x1048 [2]: { name: "Charlie", dist: 20, dur: 30, freq:  5 }   <-- end, end - i
```

**במהלך ההחלפה (`const BusLine tmp = *line1; *line1 = *line2; *line2 = tmp;`):**

```text
  tmp (stack): { name: "Dan", dist: 12, dur: 25, freq: 10 }
```

**אחרי `swap_lines(j, j + 1)`:**

```text
  0x1000 [0]: { name: "Alice",   dist:  7, dur: 15, freq: 20 }   <-- start, j
  0x1024 [1]: { name: "Dan",     dist: 12, dur: 25, freq: 10 }   <-- j + 1
  0x1048 [2]: { name: "Charlie", dist: 20, dur: 30, freq:  5 }   <-- end, end - i
```
