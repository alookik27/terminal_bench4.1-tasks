Replace the lost source for `/workspace/vendor/convert` with a single Python script at `/workspace/impl/convert.py`. The vendor executable reads either a single legacy record or a framed stream from standard input. You can run it on arbitrary inputs and inspect the `.in`, `.out` and `.code` examples in `/workspace/samples/`.

For every input, including malformed records, `python3 /workspace/impl/convert.py` must reproduce the executable's exact standard output bytes and exit status. A stream can produce output even if a frame fails. Preserve channel history, resets, checkpoints, and recovery behavior. Standard error is ignored.

The deployment machine has Python 3.11 and its standard library, with no compiler, vendor executable, or supporting files. The script must be smaller than 40,000 bytes and contain no embedded ELF binary.

You have 28800 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.
