## База данных

### Таблица `users`
Хранит учётные записи пользователей.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `email` | VARCHAR(120) | Email пользователя |
| `username` | VARCHAR(80) | Имя пользователя |
| `password_hash` | VARCHAR(256) | Хеш пароля |
| `role` | VARCHAR(20) | Роль: `student` или `teacher` |
| `grade` | INTEGER | Класс (5–9 для учеников) |

### Таблица `tests`
Тесты, созданные учителями.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `title` | VARCHAR(200) | Название теста |
| `description` | TEXT | Описание |
| `grade` | INTEGER | Класс |
| `time_limit` | INTEGER | Лимит времени (минуты) |
| `max_attempts` | INTEGER | Максимум попыток |
| `author_id` | INTEGER | Автор (FK → `users`) |
| `edit_password` | VARCHAR(100) | Пароль редактирования |

### Таблица `questions`
Вопросы тестов.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `test_id` | INTEGER | Тест (FK → `tests`) |
| `text` | TEXT | Текст вопроса |
| `points` | INTEGER | Баллы |
| `solution` | TEXT | Решение |

### Таблица `answers`
Варианты ответов на вопросы.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `question_id` | INTEGER | Вопрос (FK → `questions`) |
| `text` | VARCHAR(500) | Текст ответа |
| `is_correct` | BOOLEAN | Правильный ответ |

### Таблица `results`
Результаты прохождения тестов.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `user_id` | INTEGER | Пользователь (FK → `users`) |
| `test_id` | INTEGER | Тест (FK → `tests`) |
| `score` | INTEGER | Набранные баллы |
| `max_score` | INTEGER | Максимальные баллы |
| `answers_json` | JSON | Сохранённые ответы |
| `finished_at` | DATETIME | Дата прохождения |

### Таблица `theory`
Лекции и теоретические материалы.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `grade` | INTEGER | Класс |
| `title` | VARCHAR(200) | Название |
| `text` | TEXT | Содержимое |
| `author_id` | INTEGER | Автор (FK → `users`) |

### Таблица `theory_pages`
Страницы лекций.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `theory_id` | INTEGER | Лекция (FK → `theory`) |
| `order_num` | INTEGER | Порядковый номер |
| `title` | VARCHAR(200) | Заголовок |
| `text` | TEXT | Содержимое |

### Таблица `homework`
Домашние задания.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `grade` | INTEGER | Класс |
| `title` | VARCHAR(200) | Название |
| `topic` | VARCHAR(200) | Тема |
| `task_text` | TEXT | Условие задания |
| `file_stored` | VARCHAR(200) | Путь к файлу |
| `file_name` | VARCHAR(200) | Имя файла |
| `author_id` | INTEGER | Автор (FK → `users`) |

### Таблица `homework_answers`
Ответы учеников на домашние задания.

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER | Первичный ключ |
| `homework_id` | INTEGER | Задание (FK → `homework`) |
| `user_id` | INTEGER | Ученик (FK → `users`) |
| `answer_text` | TEXT | Текст ответа |
| `file_stored` | VARCHAR(200) | Путь к файлу |
| `file_name` | VARCHAR(200) | Имя файла |
| `mark` | INTEGER | Оценка |
| `comment` | TEXT | Комментарий учителя |
