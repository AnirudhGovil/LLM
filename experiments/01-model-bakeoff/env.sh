# Source this: paths to the llama.cpp build and the models folder.
# The build is llama.cpp v1.2.0 (b13368) compiled against CUDA 12.2, because the
# official CUDA 12.8 binaries do not run on NVIDIA driver 535 (see README).
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LLAMA_DIR="${LLAMA_DIR:-$REPO/tools/llama.cpp/b13368-cuda12.2/out}"
LLAMA_BIN="$LLAMA_DIR/bin"
export LD_LIBRARY_PATH="$LLAMA_BIN:$LLAMA_DIR/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
MODELS="$REPO/models"
