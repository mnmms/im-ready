# Enable the shared git hooks in .githooks for this clone (run once per clone)
$root = git rev-parse --show-toplevel
git -C $root config core.hooksPath .githooks
Write-Host "git hooks enabled: core.hooksPath = $(git -C $root config core.hooksPath)"
