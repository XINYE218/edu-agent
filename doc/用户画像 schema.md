| 字段                 |                   | 类型             | 取值                                                         | 说明                                                         |
| -------------------- | ----------------- | ---------------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| `major`              | 专业背景          | string \| null   | 自由文本，≤40 字                                             | Python 做一次归一化（"计科"→"计算机科学与技术"），Java 只存不判断 |
| `knowledge_level`    | 知识基础          | enum \| null     | `none` / `beginner` / `intermediate` / `advanced`            | 零基础、入门、中等、较好                                     |
| `cognitive_style`    | 认知风格          | enum \| null     | `visual` / `verbal` / `hands_on` / `logical`                 | 单值，取置信度最高者，不做多标签                             |
| `weak_points`        | 易错点 / 知识短板 | string[] \| null | 1~5 项，每项 ≤20 字                                          | 自由文本（面向 Prompt），Java 侧不做枚举化，用于匹配         |
| `learning_goal`      | 学习目标          | enum \| null     | `exam_pass` / `exam_high` / `skill_job` / `interest` / `project` | 枚举化才能参与推荐计算                                       |
| `learning_goal_text` |                   | string \| null   | ≤60 字                                                       | 目标原文，附属字段不算第 7 维，喂 Prompt 用                  |
| `learning_habit`     | 学习偏好          | enum \| null     | `video_first` / `doc_first` / `code_first` / `exercise_first` | 刻意对齐资源类型（讲义/导图/题目/案例），推送直接可用        |

