#!/usr/bin/env python3
# шаг 1/2
# переменная DJANGO_SETTINGS_MODULE
import os
# аргументы командной строки
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "paperless.settings")

    # запуск команды Django (runserver, migrate и т.д.)
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
# конец шага 1/2
