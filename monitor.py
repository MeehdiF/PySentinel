
import os
import shutil
from datetime import datetime


def convert_size(size):
    if size < 1024:
        return str(size) + " B"

    elif size < 1024 ** 2:
        return str(round(size / 1024, 2)) + " KB"

    elif size < 1024 ** 3:
        return str(round(size / (1024 ** 2), 2)) + " MB"

    else:
        return str(round(size / (1024 ** 3), 2)) + " GB"


def get_folder_size(folder_path):
    total_size = 0

    for root, dirs, files in os.walk(folder_path):
        for name in files:
            file_path = os.path.join(root, name)

            try:
                total_size += os.path.getsize(file_path)
            except OSError:
                continue

    return total_size


def get_largest_files(folder_path):
    files_list = []

    for root, dirs, files in os.walk(folder_path):
        for name in files:
            file_path = os.path.join(root, name)

            try:
                file_size = os.path.getsize(file_path)
                files_list.append((file_size, file_path))
            except OSError:
                continue

    files_list.sort(reverse=True)

    return files_list[:5]


def save_report(free_percent, folder_size):
    current_time = datetime.now()

    with open("health_log.txt", "a", encoding="utf-8") as file:
        file.write(
            f"{current_time} | Free Disk: {round(free_percent, 2)}% "
            f"| Folder Size: {convert_size(folder_size)}\n"
        )


def main():
    print("SYSTEM HEALTH SNAPSHOT")
    print("------------------------------")

    folder_path = input(
        "Enter folder path (press Enter for current folder): "
    )

    if folder_path == "":
        folder_path = os.getcwd()

    folder_path = os.path.abspath(os.path.expanduser(folder_path))

    if not os.path.isdir(folder_path):
        print("Invalid folder path!")
        return

    total, used, free = shutil.disk_usage(folder_path)

    free_percent = (free / total) * 100

    print("\nDISK INFORMATION")
    print("Total:", convert_size(total))
    print("Used:", convert_size(used))
    print("Free:", convert_size(free))
    print("Free percentage:", round(free_percent, 2), "%")

    folder_size = get_folder_size(folder_path)

    print("\nFOLDER INFORMATION")
    print("Folder:", folder_path)
    print("Folder size:", convert_size(folder_size))

    largest_files = get_largest_files(folder_path)

    print("\nLARGEST FILES")

    if not largest_files:
        print("No files found.")

    else:
        for number, (size, path) in enumerate(largest_files, start=1):
            print("\nFile number:", number)
            print("Name:", os.path.basename(path))
            print("Size:", convert_size(size))
            print("Path:", path)

    save_report(free_percent, folder_size)

    print("\nReport saved successfully!")


if __name__ == "__main__":
    main()
