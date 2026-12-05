#!/usr/bin/env python3
"""Smoke-test the Java lab using only synthetic data and temporary keys."""

import os
from pathlib import Path
import secrets
import select
import shutil
import string
import subprocess
import tempfile
import time


ROOT = Path(__file__).resolve().parent
CLASSES = ("KeyGen.KeyGen", "Sender.Sender", "Receiver.Receiver")
TIMEOUT = 30


def run_java(class_name, classes, work, prompts):
    """Reply after each prompt because Sender uses a separate Scanner per reply."""
    with subprocess.Popen(
        ["java", "-cp", str(classes), class_name],
        cwd=work,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    ) as process:
        try:
            output = bytearray()
            deadline = time.monotonic() + TIMEOUT

            def read_chunk():
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                    raise TimeoutError(f"{class_name} did not finish in time")
                return os.read(process.stdout.fileno(), 4096)

            for prompt, answer in prompts:
                while prompt not in output:
                    chunk = read_chunk()
                    if not chunk:
                        raise RuntimeError(f"{class_name} exited before an expected prompt")
                    output.extend(chunk)
                process.stdin.write(answer.encode("ascii") + b"\n")
                process.stdin.flush()

            process.stdin.close()
            while True:
                chunk = read_chunk()
                if not chunk:
                    break
                output.extend(chunk)
            if process.wait(timeout=max(0.01, deadline - time.monotonic())) != 0:
                raise RuntimeError(f"{class_name} exited unsuccessfully")
            # Java logs demo key material; do not print the raw transcript.
            return bytes(output)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    sources = [str(ROOT / (name.replace(".", "/") + ".java")) for name in CLASSES]
    with tempfile.TemporaryDirectory(prefix="java-envelope-demo-") as tmp:
        work = Path(tmp)
        classes = work / "classes"
        classes.mkdir()
        subprocess.run(["javac", "-d", str(classes), *sources], check=True, timeout=TIMEOUT)

        keygen_dir, sender_dir, receiver_dir = (
            work / name for name in ("KeyGen", "Sender", "Receiver")
        )
        for directory in (keygen_dir, sender_dir, receiver_dir):
            directory.mkdir()

        sample = bytes(range(256)) * 40
        (sender_dir / "input.bin").write_bytes(sample)
        alphabet = string.ascii_letters + string.digits
        key = "".join(secrets.choice(alphabet) for _ in range(16))
        run_java(CLASSES[0], classes, keygen_dir, [(b"Enter a 16-character AES key:", key)])

        def sender(corrupt):
            run_java(
                CLASSES[1], classes, sender_dir, [
                    (b"Input the name of the message file:", "input.bin"),
                    (b"(Y or N):", "Y" if corrupt else "N"),
                ],
            )

            for artifact in ("message.aescipher", "kxy.rsacipher", "message.khmac"):
                shutil.copyfile(sender_dir / artifact, receiver_dir / artifact)

        def receiver(output_name):
            return run_java(
                CLASSES[2], classes, receiver_dir,
                [(b"Input the name of the message file:", output_name)],
            ).splitlines()

        sender(False)
        normal = receiver("round-trip.bin")
        require(b"Authentication PASSED" in normal, "Normal digest did not verify")
        require((receiver_dir / "round-trip.bin").read_bytes() == sample, "Round trip changed the bytes")
        print("PASS: Round trip recovered the original bytes; verification passed.")

        sender(True)
        invalid = receiver("invalid-digest.bin")
        require(b"Authentication FAILED" in invalid, "Invalid digest did not report failure")
        require(b"Authentication PASSED" not in invalid, "Invalid digest reported success")
        print("PASS: Invalid demo digest was reported as a verification failure.")


if __name__ == "__main__":
    main()
