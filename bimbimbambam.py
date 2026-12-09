from pathlib import Path
import shutil
import time


RUN_OPSEC = "run opsec"
CREATE_COMMAND = "create own commands"
EDIT_COMMAND = "edit"
EXIT = "exit"
i = "bim"
a = "bam"

def show_commands():
    print("\nCommands:")
    print(f"r - {RUN_OPSEC}")
    print(f"c - {CREATE_COMMAND}")
    print(f"ed - {EDIT_COMMAND} (edit this program)")
    print(f"e - {EXIT}")


def run_opsec():
    answer = input("\nAre you Elliot Alderson? (y/n): ").strip().lower()

    if answer == "y":
        print("\nYou have opsec.")
    elif answer == "n":
        print("\nYou do not have opsec :(")
    else:
        print("\nPlease answer with y or n.")


def run_target(command):
    if command == "r":
        run_opsec()


def create_command():
    print("\nCreate a command")
    print("Available targets: r = run opsec")
    print("Available settings: presl, pstsl, loop")

    choice = input("Choose a target (r): ").strip().lower()
    if choice != "r":
        print("Unknown target.")
        return

    flag = input("Choose a setting (presl/pstsl/loop): ").strip().lower()
    if flag not in {"presl", "pstsl", "loop"}:
        print("Unknown setting.")
        return

    target = input("Enter a name for this command: ").strip()
    if not target:
        print("The command name cannot be empty.")
        return

    print(f"\nCommand: {target}")
    print(f"Target: {choice}")
    print(f"Setting: {flag}")

    confirm = input("Run this command? (y/n): ").strip().lower()
    if confirm != "y":
        print("Command cancelled.")
        return

    if flag == "presl":
        print("Waiting 5 seconds...")
        time.sleep(5)
        run_target(choice)
    elif flag == "pstsl":
        run_target(choice)
        print("Waiting 5 seconds...")
        time.sleep(5)
    else:
        try:
            amount = int(input("How many times should it run? ").strip())
        except ValueError:
            print("Please enter a whole number.")
            return

        if amount < 1:
            print("The loop amount must be at least 1.")
            return

        for _ in range(amount):
            run_target(choice)


def _read_source():
    """Read this program's source file so editor changes affect future runs."""
    return Path(__file__).read_text(encoding="utf-8").splitlines()


def _show_source(lines):
    print()
    for number, line in enumerate(lines, start=1):
        print(f"{number:>4}: {line}")


def _read_new_lines():
    print("Enter code one line at a time. Enter a single '.' when finished.")
    new_lines = []
    while True:
        try:
            line = input(f"{len(new_lines) + 1:>4}> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if line == ".":
            return new_lines
        new_lines.append(line)


def edit_source():
    """Provide a small terminal editor for this file's source code."""
    try:
        lines = _read_source()
    except OSError as error:
        print(f"Could not read the source file: {error}")
        return

    print("\nEditor mode")
    print("Commands: show, add, insert, replace, delete, save, cancel")

    while True:
        try:
            action = input("edit> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nEdit cancelled.")
            return

        if action in {"show", "s"}:
            _show_source(lines)
        elif action in {"add", "a"}:
            new_lines = _read_new_lines()
            if new_lines is not None:
                lines.extend(new_lines)
        elif action in {"insert", "i", "replace", "r", "delete", "d"}:
            try:
                line_number = int(input("Line number: ").strip())
            except ValueError:
                print("Please enter a valid line number.")
                continue

            if not 1 <= line_number <= len(lines):
                print("That line number does not exist.")
                continue

            index = line_number - 1
            if action in {"insert", "i"}:
                new_lines = _read_new_lines()
                if new_lines is not None:
                    lines[index:index] = new_lines
            elif action in {"replace", "r"}:
                new_lines = _read_new_lines()
                if new_lines is not None:
                    lines[index:index + 1] = new_lines
            else:
                del lines[index]
                print(f"Deleted line {line_number}.")
        elif action in {"save", "s!"}:
            source_path = Path(__file__)
            backup_path = source_path.with_suffix(source_path.suffix + ".bak")
            try:
                shutil.copy2(source_path, backup_path)
                source_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            except OSError as error:
                print(f"Could not save changes: {error}")
                return
            print(f"Saved. Backup created at {backup_path.name}.")
            return
        elif action in {"cancel", "c", "exit", "e"}:
            print("Edit cancelled; no changes were saved.")
            return
        elif not action:
            print("Enter an editor command. Type 'cancel' to leave.")
        else:
            print("Unknown editor command. Use: show, add, insert, replace, delete, save, cancel")


def main():
    print("Welcome to the bimbimbambam multitool.")
    print("Type commands to see the command list.")

    while True:
        try:
            command = input("\n> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if command in {"commands", "command", "help"}:
            show_commands()
        elif command in {"r", RUN_OPSEC}:
            run_opsec()
        elif command in {"c", CREATE_COMMAND}:
            create_command()
        elif command in {"ed", EDIT_COMMAND, "editor", "edit mode"}:
            edit_source()
        elif command in {"e", EXIT, "quit"}:
            print("\nGoodbye.")
            break
        elif not command:
            print("Please enter a command.")
        else:
            print("Unknown command. Type commands to see the list.")


if __name__ == "__main__":
    main()
