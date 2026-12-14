# UI mockups

Six phone screens (390×844) exported from the design canvas. They are HTML in a design-tool format: the markup and inline styles are the reference, while the `<x-dc>`, `<sc-for>`, `<sc-if>` tags and the `DCLogic` script are the design tool's own runtime. Rebuild them as React components; do not copy that runtime.

| File | Screen |
| --- | --- |
| `Main.dc.html` | Course map: phase tabs, unit banner, lesson path, friend marker, bottom nav |
| `Lesson.dc.html` | Lesson: "order the steps" exercise, check / correct / wrong states |
| `Feedback.dc.html` | Lesson: wrong answer on fill-the-blank, explanation, source citation, report button |
| `Upload.dc.html` | New phase: uploaded files, AI-proposed outline, correction card, approve |
| `Friends.dc.html` | Friends: privacy selector, duel invite, weekly leaderboard, activity feed |
| `Challenge.dc.html` | Weekly challenge: intro, problem list, friends' scores, start |

## Design tokens

| Token | Value |
| --- | --- |
| background | `#F6F5F1` |
| surface | `#FFFFFF` |
| ink | `#15161A` |
| muted text | `#5C5F66` |
| border | `#E4E2DB` |
| primary (orange) | `#C2410C`, soft `#FFE8DC`, pressed shadow `#8A2E08` |
| correct (green) | `#15803D`, soft `#DCF5E3`, text `#14532D` |
| social (violet) | `#5B3FD6`, soft `#ECE8FF`, text `#3B2A99` |
| XP (amber) | `#B45309` |
| headings | Space Grotesk 500–700 |
| body | Inter 400–700 |
| radius | 12–16px cards, 999px pills |
| touch targets | at least 44px |
