import subprocess
import webbrowser
import os
import re
import glob


# ============================================================
# FIND APPLICATION IN WINDOWS
# ============================================================

def find_application(app_name):

    app_name = app_name.lower().strip()

    # --------------------------------------------
    # 1. Search Start Menu shortcuts
    # --------------------------------------------

    start_menu_locations = [

        os.path.expandvars(
            r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"
        ),

        os.path.expandvars(
            r"%PROGRAMDATA%\Microsoft\Windows\Start Menu\Programs"
        )
    ]

    for location in start_menu_locations:

        if not os.path.exists(location):
            continue

        for root, dirs, files in os.walk(location):

            for file in files:

                if file.lower().endswith(".lnk"):

                    name = os.path.splitext(
                        file
                    )[0].lower()

                    if (
                        app_name == name
                        or app_name in name
                        or name in app_name
                    ):

                        return os.path.join(
                            root,
                            file
                        )


    # --------------------------------------------
    # 2. Search common Program locations
    # --------------------------------------------

    program_locations = [

        os.environ.get(
            "PROGRAMFILES",
            r"C:\Program Files"
        ),

        os.environ.get(
            "PROGRAMFILES(X86)",
            r"C:\Program Files (x86)"
        ),

        os.path.expandvars(
            r"%LOCALAPPDATA%\Programs"
        )
    ]


    for location in program_locations:

        if not os.path.exists(location):
            continue

        try:

            for root, dirs, files in os.walk(location):

                # Prevent extremely large searches
                if len(root.split(os.sep)) > 7:
                    dirs[:] = []

                for file in files:

                    if file.lower().endswith(".exe"):

                        filename = os.path.splitext(
                            file
                        )[0].lower()

                        if (
                            app_name == filename
                            or app_name in filename
                            or filename in app_name
                        ):

                            return os.path.join(
                                root,
                                file
                            )

        except Exception:

            continue


    return None


# ============================================================
# OPEN APPLICATION
# ============================================================

def open_application(app_name):

    path = find_application(
        app_name
    )

    if path:

        try:

            os.startfile(path)

            return True

        except Exception as e:

            print(
                "Error opening application:",
                e
            )

    return False


# ============================================================
# MAIN COMMAND PROCESSOR
# ============================================================

def process_command(command):

    command = command.lower().strip()


    # --------------------------------------------
    # Remove common words
    # --------------------------------------------

    remove_words = [
        "please",
        "open",
        "launch",
        "start",
        "run"
    ]

    for word in remove_words:

        command = re.sub(
            r"\b" + word + r"\b",
            "",
            command
        )


    command = command.strip()


    # ========================================================
    # SPECIAL WINDOWS APPLICATIONS
    # ========================================================

    if (
        command == "calculator"
        or command == "calc"
    ):

        subprocess.Popen(
            "calc.exe"
        )

        return "Opening Calculator"


    elif command == "notepad":

        subprocess.Popen(
            "notepad.exe"
        )

        return "Opening Notepad"


    elif command == "paint":

        subprocess.Popen(
            "mspaint.exe"
        )

        return "Opening Paint"


    elif (
        command == "file explorer"
        or command == "explorer"
    ):

        subprocess.Popen(
            "explorer.exe"
        )

        return "Opening File Explorer"


    elif command == "command prompt":

        subprocess.Popen(
            "cmd.exe"
        )

        return "Opening Command Prompt"


    elif command == "powershell":

        subprocess.Popen(
            "powershell.exe"
        )

        return "Opening PowerShell"


    elif command == "task manager":

        subprocess.Popen(
            "taskmgr.exe"
        )

        return "Opening Task Manager"


    # ========================================================
    # WEBSITES
    # ========================================================

    elif command == "youtube":

        webbrowser.open(
            "https://www.youtube.com"
        )

        return "Opening YouTube"


    elif command == "google":

        webbrowser.open(
            "https://www.google.com"
        )

        return "Opening Google"


    elif command == "gmail":

        webbrowser.open(
            "https://mail.google.com"
        )

        return "Opening Gmail"


    elif command == "instagram":

        webbrowser.open(
            "https://www.instagram.com"
        )

        return "Opening Instagram"


    elif command == "facebook":

        webbrowser.open(
            "https://www.facebook.com"
        )

        return "Opening Facebook"


    elif command == "whatsapp web":

        webbrowser.open(
            "https://web.whatsapp.com"
        )

        return "Opening WhatsApp Web"


    elif command == "github":

        webbrowser.open(
            "https://github.com"
        )

        return "Opening GitHub"


    elif command == "chatgpt":

        webbrowser.open(
            "https://chatgpt.com"
        )

        return "Opening ChatGPT"


    # ========================================================
    # SEARCH INSTALLED APPLICATION
    # ========================================================

    elif command:

        st = None

        # Tell terminal what application is being searched
        print(
            f"Searching Windows for: {command}"
        )


        found = open_application(
            command
        )


        if found:

            return (
                f"Opening {command.title()}"
            )


    # ========================================================
    # UNKNOWN
    # ========================================================

    return (
        "Sorry, I could not find that application "
        "on this computer."
    )


# ============================================================
# SPEAK FUNCTION
# ============================================================

def speak(text):

    print(text)