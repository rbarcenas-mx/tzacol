# Using your SSH key

Your key stays on your computer. The container uses it through your editor, which lends it while it is connected. For that, your computer needs an SSH agent with the key loaded.

Check it, on your computer:

```bash
ssh-add -l
```

It must list your key. `ssh -T git@github.com` is not enough: it also works by reading the key from its file, and the container cannot do that.

## Linux and WSL2

WSL2 does not start an agent. This keeps a single one for every terminal:

```bash
cat >> ~/.bashrc <<'EOF'

# One SSH agent for every terminal
export SSH_AUTH_SOCK="$HOME/.ssh/agent.sock"
ssh-add -l >/dev/null 2>&1
if [ $? -eq 2 ]; then
  rm -f "$SSH_AUTH_SOCK"
  ssh-agent -a "$SSH_AUTH_SOCK" >/dev/null
fi
EOF
source ~/.bashrc
ssh-add
```

After a restart the agent is empty: run `ssh-add` again. If your desktop already starts an agent, you only need `ssh-add`.

## macOS

macOS starts the agent. Load the key once, and it stays in the keychain:

```bash
ssh-add --apple-use-keychain ~/.ssh/id_ed25519
```

## Windows

In PowerShell as administrator, once:

```powershell
Set-Service ssh-agent -StartupType Automatic
Start-Service ssh-agent
```

Then, in an ordinary PowerShell:

```powershell
ssh-add $HOME\.ssh\id_ed25519
```

If your project lives in WSL2, follow the WSL2 steps instead: the editor uses the agent of the side where the project is.

## Check it inside

Close the editor completely, open the project again and choose **Reopen in Container**. In its terminal:

```bash
ssh -T git@github.com
tz-health
```

`tz-health` must say `SSH key lent by the computer` and `no SSH key stored here`. In `tzacol shell` there is no key, because no editor is lending it.

To confirm each use of the key on your computer, load it with `ssh-add -c`. On some systems this needs a program that shows the question, such as `ssh-askpass`.
