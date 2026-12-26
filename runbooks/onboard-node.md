*For node agents: follow it for your machine's inventory task, T0-02-`<node>`, while the machine is held. For the owner: the same steps add a machine later.*

# Onboarding a machine

Everything here is allowed while the machine is held. Nothing is installed, downloaded, started or loaded. Read only the clone and what the collector reads; never open, list or search the owner's personal files or folders. Run no other system-information command, such as `systeminfo`, `hostnamectl`, `ipconfig` or `ifconfig`: the collector redacts its output before you see it, and they do not.

1. **Update.** In the clone, run `git switch main` and `git pull --ff-only`.
   - Record: the UTC time, `git rev-parse HEAD`, and that `git config core.hooksPath` prints `.githooks`. If it does not, run `git config core.hooksPath .githooks` and record that you did.
2. **Find your task** in [tasks.json](../iterations/000/tasks.json): `T0-02-<node>`, owner `<node>`, status `assigned`. If there is none, stop and tell the owner.
3. **Branch:** `git switch -c <node>/T0-02-<node>`.
4. **Run the collector** (in a clone with a `.venv` folder, use `.venv/bin/python` here and below; otherwise `python3` on Linux and macOS):

   ```sh
   python scripts/inventory/collect.py --node <node> --out inventory/nodes/<node> --baseline <commit>
   ```

   - Record: the two paths it prints.
   - If Python is missing or older than 3.9, stop and report it. Do not install anything while held; the owner may.
5. **Confirm the machine** from the collector's record: compare its OS, CPU and GPU with the machine's row in `owner.md`.
   - Record: match, or each difference. On a mismatch, stop and tell the owner. A small naming difference, such as a version number the owner left out, is a note, not a mismatch.
6. **Check for private data.** Read both files. Then run `python scripts/validate/private_scan.py inventory/nodes/<node>`.
   - Before the first commit, fix any private value by hand, such as a volume label with a name in it.
   - Record: the scan's last line.
7. **Write the notes record**, `inventory/nodes/<node>/<YYYYMMDDTHHMMZ>-onboarding.md`. Its first line is `*For agents and the owner: onboarding notes of <node>, <UTC>.*` Then give:
   - node, task, baseline commit, UTC, and state `observed`;
   - a link to the collector's record;
   - engines and models already on the machine, without running them: engines from the record's engines list, model files only from each engine's documented model and cache folders, never from a search of the home folder;
   - the owner's protected work on this machine, from `owner.md`: its jobs and the signal the owner named for each one's end, and its recurring windows in UTC;
   - free disk space for models;
   - whether an overlay client is installed, from the tools list, without probing the network;
   - every unknown, such as power limits, the PCIe link, memory channels and engine versions;
   - questions for the owner.
8. **List existing model files** in `inventory/nodes/<node>/models.json`, if there are any, with each licence ([models guide](../docs/models.md#licences); shape in [the schema](../inventory/schema.json)). If you cannot find a licence, write `unclear`.
9. **Validate:** `python scripts/validate/check.py` must end with `0 problems`.
10. **Commit and push the branch:**

    ```sh
    git add inventory/nodes/<node>
    git commit -m "T0-02-<node>: inventory of <node>"
    git push -u origin <node>/T0-02-<node>
    ```

    - Record: the commit id.
11. **Report** to the owner, in your session: node, task, baseline commit, UTC, branch and commit, evidence paths, what you found, what is unknown, the protected work, "held", blockers, and the next decision needed.
