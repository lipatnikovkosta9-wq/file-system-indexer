import os
import hashlib
import json
import sys
from datetime import datetime
from collections import defaultdict
from pathlib import Path

class FileIndexer: # Класс для индексации файловой системы
    def __init__(self):
        self.index = {}
        self.hash_index = defaultdict(list)

    def calculate_hash(self, filepath, block_size=65536): #Вычисляет SHA256 хеш файла
        hasher = hashlib.sha256()
        try:
            with open(filepath, 'rb') as f:
                while True:
                    data = f.read(block_size)
                    if not data:
                        break
                    hasher.update(data)
            return hasher.hexdigest()
        except (PermissionError, OSError) as e:
            print(f"Ошибка доступа к файлу {filepath}: {e}")
            return None

    def get_file_info(self, filepath): # Получает информацию о файле
        try:
            stat = os.stat(filepath)
            return {
                'path': filepath,
                'size': stat.st_size,
                'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'hash': None
            }
        except (PermissionError, OSError) as e:
            print(f"Ошибка получения информации о файле {filepath}: {e}")
            return None

    def format_size(self, size): # Форматирует размер в читаемый вид
        for unit in ['Б', 'КБ', 'МБ', 'ГБ', 'ТБ']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} ПБ"

    def scan_directory(self, directory, calculate_hashes=True): # Сканирует директорию и индексирует все файлы
        print(f"\nСканирование директории: {directory}")
        print("=" * 60)

        file_count = 0
        total_size = 0

        try:
            for root, dirs, files in os.walk(directory):
                for filename in files:
                    filepath = os.path.join(root, filename)

                    file_info = self.get_file_info(filepath)
                    if file_info:
                        if calculate_hashes:
                            print(f"Обработка: {filepath}")
                            file_hash = self.calculate_hash(filepath)
                            if file_hash:
                                file_info['hash'] = file_hash
                                self.hash_index[file_hash].append(filepath)

                        self.index[filepath] = file_info
                        file_count += 1
                        total_size += file_info['size']

        except (PermissionError, OSError) as e:
            print(f"Ошибка доступа к директории {directory}: {e}")

        print(f"\nПроиндексировано файлов: {file_count}")
        print(f"Общий размер: {self.format_size(total_size)}")

        return file_count

    def find_duplicates(self): # Находит дубликаты файлов по хешу
        print("\nПоиск дубликатов...")
        print("=" * 60)

        duplicates = {}
        for file_hash, files in self.hash_index.items():
            if len(files) > 1:
                duplicates[file_hash] = files

        if duplicates:
            total_waste = 0
            print(f"\nНайдено групп дубликатов: {len(duplicates)}\n")

            for i, (file_hash, files) in enumerate(duplicates.items(), 1):
                file_size = self.index[files[0]]['size']
                waste = file_size * (len(files) - 1)
                total_waste += waste

                print(f"Группа {i} (хеш: {file_hash[:16]}...):")
                print(f"  Размер файла: {self.format_size(file_size)}")
                print(f"  Количество копий: {len(files)}")
                print(f"  Потери места: {self.format_size(waste)}")
                print("  Файлы:")
                for filepath in files:
                    print(f"    - {filepath}")
                print()

            print(f"Общие потери места: {self.format_size(total_waste)}")
        else:
            print("Дубликаты не найдены")

        return duplicates

    def compare_backups(self, source_dir, backup_dir): # Сравнивает исходную директорию с резервной копией
        print(f"\nСравнение резервных копий...")
        print("=" * 60)
        print(f"Источник: {source_dir}")
        print(f"Резервная копия: {backup_dir}")
        print()

        # Создаем отдельные индексы для каждой директории
        source_index = {}
        backup_index = {}

        # Сканируем источник
        print("Сканирование исходной директории...")
        for root, dirs, files in os.walk(source_dir):
            for filename in files:
                filepath = os.path.join(root, filename)
                rel_path = os.path.relpath(filepath, source_dir)
                file_info = self.get_file_info(filepath)
                if file_info:
                    file_info['hash'] = self.calculate_hash(filepath)
                    source_index[rel_path] = file_info

        # Сканируем резервную копию
        print("Сканирование резервной копии...")
        for root, dirs, files in os.walk(backup_dir):
            for filename in files:
                filepath = os.path.join(root, filename)
                rel_path = os.path.relpath(filepath, backup_dir)
                file_info = self.get_file_info(filepath)
                if file_info:
                    file_info['hash'] = self.calculate_hash(filepath)
                    backup_index[rel_path] = file_info

        # Анализ различий
        missing_in_backup = []
        missing_in_source = []
        modified_files = []
        identical_files = []

        for rel_path, source_info in source_index.items():
            if rel_path not in backup_index:
                missing_in_backup.append(rel_path)
            elif source_info['hash'] != backup_index[rel_path]['hash']:
                modified_files.append(rel_path)
            else:
                identical_files.append(rel_path)

        for rel_path in backup_index:
            if rel_path not in source_index:
                missing_in_source.append(rel_path)

        print("\nРЕЗУЛЬТАТЫ СРАВНЕНИЯ:")
        print("=" * 60)

        print(f"\nИдентичные файлы: {len(identical_files)}")

        if missing_in_backup:
            print(f"\nОтсутствуют в резервной копии ({len(missing_in_backup)}):")
            for filepath in missing_in_backup[:10]:
                print(f"  - {filepath}")
            if len(missing_in_backup) > 10:
                print(f"  ... и еще {len(missing_in_backup) - 10} файлов")

        if modified_files:
            print(f"\nИзменены ({len(modified_files)}):")
            for filepath in modified_files[:10]:
                print(f"  - {filepath}")
            if len(modified_files) > 10:
                print(f"  ... и еще {len(modified_files) - 10} файлов")

        if missing_in_source:
            print(f"\nТолько в резервной копии ({len(missing_in_source)}):")
            for filepath in missing_in_source[:10]:
                print(f"  - {filepath}")
            if len(missing_in_source) > 10:
                print(f"  ... и еще {len(missing_in_source) - 10} файлов")

        if not missing_in_backup and not modified_files:
            print("\nРезервная копия полностью актуальна!")

        return {
            'identical': identical_files,
            'missing_in_backup': missing_in_backup,
            'modified': modified_files,
            'missing_in_source': missing_in_source
        }

    def save_index(self, filename='index.json'): # Сохраняет индекс в JSON файл
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'files': self.index
            }, f, indent=2, ensure_ascii=False)
        print(f"\nИндекс сохранен в {filename}")

    def load_index(self, filename='index.json'): # Загружает индекс из JSON файла
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.index = data['files']

                # Восстанавливаем hash_index
                for filepath, info in self.index.items():
                    if info.get('hash'):
                        self.hash_index[info['hash']].append(filepath)

                print(f"Индекс загружен из {filename}")
                print(f"Создан: {data['timestamp']}")
                return True
        except FileNotFoundError:
            print(f"Файл {filename} не найден")
            return False

    def show_statistics(self): # Показывает статистику по проиндексированным файлам
        print("\nСТАТИСТИКА:")
        print("=" * 60)

        total_files = len(self.index)
        total_size = sum(info['size'] for info in self.index.values())

        # Группировка по расширениям
        extensions = defaultdict(lambda: {'count': 0, 'size': 0})
        for filepath, info in self.index.items():
            ext = os.path.splitext(filepath)[1].lower() or 'без расширения'
            extensions[ext]['count'] += 1
            extensions[ext]['size'] += info['size']

        print(f"Всего файлов: {total_files}")
        print(f"Общий размер: {self.format_size(total_size)}")
        print(f"\nТоп-10 типов файлов:")

        sorted_ext = sorted(extensions.items(), key=lambda x: x[1]['size'], reverse=True)
        for i, (ext, data) in enumerate(sorted_ext[:10], 1):
            print(f"  {i}. {ext}: {data['count']} файлов, {self.format_size(data['size'])}")

def print_menu(): # Главное меню
    print("\n" + "=" * 60)
    print("ИНДЕКСАТОР ФАЙЛОВОЙ СИСТЕМЫ")
    print("=" * 60)
    print("1. Сканировать директорию")
    print("2. Найти дубликаты")
    print("3. Сравнить с резервной копией")
    print("4. Показать статистику")
    print("5. Сохранить индекс")
    print("6. Загрузить индекс")
    print("0. Выход")
    print("=" * 60)

def main():
    indexer = FileIndexer()

    while True:
        print_menu()
        choice = input("\nВыберите действие: ").strip()

        if choice == '1':
            directory = input("Введите путь к директории: ").strip()
            if os.path.isdir(directory):
                calc_hash = input("Вычислять хеши? (да/нет) [да]: ").strip().lower()
                calculate = calc_hash != 'нет'
                indexer.scan_directory(directory, calculate)
            else:
                print("Директория не найдена!")

        elif choice == '2':
            if not indexer.hash_index:
                print("Сначала просканируйте директорию с вычислением хешей!")
            else:
                indexer.find_duplicates()

        elif choice == '3':
            source = input("Введите путь к исходной директории: ").strip()
            backup = input("Введите путь к резервной копии: ").strip()

            if os.path.isdir(source) and os.path.isdir(backup):
                indexer.compare_backups(source, backup)
            else:
                print("Одна или обе директории не найдены!")

        elif choice == '4':
            if indexer.index:
                indexer.show_statistics()
            else:
                print("Индекс пуст! Сначала просканируйте директорию.")

        elif choice == '5':
            filename = input("Имя файла для сохранения [index.json]: ").strip()
            indexer.save_index(filename if filename else 'index.json')

        elif choice == '6':
            filename = input("Имя файла для загрузки [index.json]: ").strip()
            indexer.load_index(filename if filename else 'index.json')

        elif choice == '0':
            print("\nДо свидания!")
            sys.exit(0)

        else:
            print("Неверный выбор!")

if __name__ == '__main__':
    main()