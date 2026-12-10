"""A made-up pair of project folders (C, Python, HTML) for trying Twinspect and for screenshots.

    python demo/make_demo.py [target]      (default: demo/out)  ->  target/project_v1, target/project_v2
"""
import os
import shutil
import sys
import time

C_V1 = """/* motor_ctrl.c - made-up demo module */
#include "motor_ctrl.h"

#define MOTOR_MAX_SPEED   (3000u)
#define MOTOR_RAMP_STEP   (25u)

static uint16 targetSpeed = 0u;

void MotorCtrl_Init(void)
{
    targetSpeed = 0u;
}

void MotorCtrl_SetSpeed(uint16 speed)
{
    if (speed > MOTOR_MAX_SPEED)
    {
        speed = MOTOR_MAX_SPEED;
    }
    targetSpeed = speed;
}

uint16 MotorCtrl_GetSpeed(void)
{
    return targetSpeed;
}
"""

C_V2 = """/* motor_ctrl.c - made-up demo module */
#include "motor_ctrl.h"
#include "diag_log.h"

#define MOTOR_MAX_SPEED   (3500u)
#define MOTOR_RAMP_STEP   (25u)

static uint16 targetSpeed = 0u;
static boolean motorEnabled = FALSE;

void MotorCtrl_Init(void)
{
    targetSpeed = 0u;
    motorEnabled = TRUE;
}

void MotorCtrl_SetSpeed(uint16 speed)
{
    if (speed > MOTOR_MAX_SPEED)
    {
        DiagLog_Report(DIAG_SPEED_CLAMPED);
        speed = MOTOR_MAX_SPEED;
    }
    targetSpeed = speed;
}

uint16 MotorCtrl_GetSpeed(void)
{
    return targetSpeed;
}
"""

H = """#ifndef MOTOR_CTRL_H
#define MOTOR_CTRL_H
#include "Std_Types.h"
void MotorCtrl_Init(void);
void MotorCtrl_SetSpeed(uint16 speed);
uint16 MotorCtrl_GetSpeed(void);
#endif
"""

PY_V1 = '''"""Build helper (made-up demo)."""
import os
import sys


def build(target, verbose=False):
    """Build one target."""
    if verbose:
        print("building", target)
    return os.system("make " + target)


if __name__ == "__main__":
    sys.exit(build(sys.argv[1]))
'''

PY_V2 = '''"""Build helper (made-up demo)."""
import os
import subprocess
import sys


def build(target, verbose=False, jobs=4):
    """Build one target with several jobs."""
    if verbose:
        print(f"building {target} with {jobs} jobs")
    return subprocess.call(["make", f"-j{jobs}", target])


if __name__ == "__main__":
    sys.exit(build(sys.argv[1]))
'''

HTML_V1 = """<!doctype html>
<html>
<head>
  <title>Demo dashboard</title>
</head>
<body>
  <h1>Status</h1>
  <p class="ok">All systems normal.</p>
</body>
</html>
"""

HTML_V2 = """<!doctype html>
<html>
<head>
  <title>Demo dashboard</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <h1>Status</h1>
  <p class="warn">One warning.</p>
</body>
</html>
"""

README = "# Demo project\n\nA made-up project to try Twinspect.\n"


def write(root, rel, text, eol="\n", age=0):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", eol))
    t = time.time() - age
    os.utime(p, (t, t))


def make(target):
    a, b = os.path.join(target, "project_v1"), os.path.join(target, "project_v2")
    for d in (a, b):
        shutil.rmtree(d, ignore_errors=True)
    day = 86400
    # identical
    for root in (a, b):
        write(root, "src/motor_ctrl.h", H, age=5 * day)
        write(root, "docs/README.md", README, age=5 * day)
    os.utime(os.path.join(b, "src", "motor_ctrl.h"), (time.time() - 5 * day,) * 2)
    # changed, right newer
    write(a, "src/motor_ctrl.c", C_V1, age=3 * day)
    write(b, "src/motor_ctrl.c", C_V2, age=1 * day)
    write(a, "tools/build.py", PY_V1, age=3 * day)
    write(b, "tools/build.py", PY_V2, age=day)
    # changed, left newer
    write(a, "web/index.html", HTML_V2, age=day)
    write(b, "web/index.html", HTML_V1, age=4 * day)
    # line endings only (minor)
    write(a, "src/config.h", "#define CFG_A 1\n#define CFG_B 2\n", age=2 * day)
    write(b, "src/config.h", "#define CFG_A 1\n#define CFG_B 2\n", eol="\r\n", age=2 * day)
    # one side only
    write(a, "src/legacy_io.c", "/* old I/O layer, removed in v2 */\nvoid LegacyIo_Init(void) {}\n", age=6 * day)
    write(b, "src/diag_log.c", "/* new diagnostic log */\nvoid DiagLog_Report(uint8 id) { (void)id; }\n", age=day)
    write(b, "src/diag_log.h", "void DiagLog_Report(uint8 id);\n", age=day)
    write(b, "web/style.css", ".warn { color: #b45309; }\n", age=day)
    write(a, "tests/test_old.py", "def test_old():\n    assert True\n", age=6 * day)
    return a, b


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    t = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "out")
    print("\n".join(make(t)))
