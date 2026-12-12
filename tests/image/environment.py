import os
import re
import subprocess

LOCAL = "127.0.0.1:5000/cronicle"
PREVIOUS = "sha256:1c817b46e6f820990bcc0b921c65e25266cea46f92a128079ae6fada7010037b"


def before_feature(context, feature):
    context.repo = LOCAL
    context.digest = os.environ["CANDIDATE_DIGEST"]
    context.previous = PREVIOUS
    assert re.fullmatch("sha256:[0-9a-f]{64}", context.digest) and context.digest != PREVIOUS
    subprocess.run(["skopeo", "copy", "--retry-times", "2", "--all", "--preserve-digests",
                    "--dest-tls-verify=false", "docker://ghcr.io/mconstant/cronicle-cli@" + PREVIOUS,
                    "docker://" + LOCAL + ":previous"], check=True, timeout=180)
