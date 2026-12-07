import subprocess

ALLOWED = {"get", "describe", "logs"}


def kubectl(*args, timeout=30):
    if not args or args[0] not in ALLOWED:
        return f"Blocked: only {sorted(ALLOWED)} commands are allowed."
    try:
        r = subprocess.run(["kubectl", *args], capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr)[-6000:] or "(no output)"
    except FileNotFoundError:
        return "kubectl is not available."
    except subprocess.TimeoutExpired:
        return "kubectl timed out."