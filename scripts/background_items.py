#!/usr/local/munkireport/munkireport-python3
# Version: 1.2 - Stop collecting generation (it changes often and forces re-upload)

import subprocess
import os
import plistlib
import sys
import platform
import re

def canonical_record(row):
    """Preserve every key/value; emit keys in sorted order for stable XML."""
    return {k: row[k] for k in sorted(row.keys())}

def stable_sort_background_items(rows):
    """Same records, deterministic order. sfltool dumpbtm list order is unstable."""
    return sorted(
        (canonical_record(row) for row in rows),
        key=lambda row: (
            row.get('user') or '',
            row.get('identifier') or '',
            row.get('url') or '',
            row.get('executable_path') or '',
            row.get('name') or '',
            row.get('type') or '',
            row.get('parent_id') or '',
            row.get('team_id') or '',
            row.get('developer_name') or '',
            row.get('assoc_bundle_id') or '',
            row.get('embedded_item_ids') or '',
            # row.get('generation') or '',
            row.get('state_enabled', 0),
            row.get('state_allowed', 0),
            row.get('state_visible', 0),
            row.get('state_notified', 0),
            row.get('btm_index') or '',
        ),
    )


def parse_disposition_states(disposition):
    """Parse disposition text and return state flags."""
    states = {}
    disposition_lower = disposition.lower()

    # Parse explicit text flags first, when present.
    if "disabled" in disposition_lower:
        states['state_enabled'] = 0
    elif "enabled" in disposition_lower:
        states['state_enabled'] = 1

    if "disallowed" in disposition_lower:
        states['state_allowed'] = 0
    elif "allowed" in disposition_lower:
        states['state_allowed'] = 1

    if "not visible" in disposition_lower or "hidden" in disposition_lower:
        states['state_visible'] = 0
    elif "visible" in disposition_lower:
        states['state_visible'] = 1

    if "not notified" in disposition_lower:
        states['state_notified'] = 0
    elif "notified" in disposition_lower:
        states['state_notified'] = 1

    # Prefer parsing bitmask from trailing value, e.g. "(0xb)" or "(11)".
    bitmask_match = re.search(r'\((0x[0-9a-fA-F]+|\d+)\)\s*$', disposition)
    if bitmask_match:
        bitmask = int(bitmask_match.group(1), 0)
        if 'state_enabled' not in states:
            states['state_enabled'] = 1 if (bitmask & 0x1) else 0
        if 'state_allowed' not in states:
            states['state_allowed'] = 1 if (bitmask & 0x2) else 0
        if 'state_visible' not in states:
            # In BTM dumps, 0x4 has been observed as hidden/not visible.
            states['state_visible'] = 0 if (bitmask & 0x4) else 1
        if 'state_notified' not in states:
            states['state_notified'] = 1 if (bitmask & 0x8) else 0

    return states

def resolve_username(uid, username_cache):
    """Resolve UID to username with per-run caching."""
    if uid in username_cache:
        return username_cache[uid]

    cmd = ['/usr/bin/id', '-un', uid]
    proc = subprocess.Popen(
        cmd,
        shell=False,
        bufsize=-1,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    (output, unused_error) = proc.communicate()
    username = output.decode("utf-8", errors="ignore").strip() or "System"
    username_cache[uid] = username
    return username

def get_background_items():

    cmd = ['/usr/bin/sfltool', 'dumpbtm']
    proc = subprocess.Popen(cmd, shell=False, bufsize=-1, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    (output, unused_error) = proc.communicate()

    btm_info = output.decode("utf-8", errors="ignore")
    out = []
    uid = ""
    user = ""
    last_btm_index = 0
    username_cache = {}

    for btm_items in btm_info.split('UUID: '):
        result = {'user': user}
        lines = btm_items.splitlines()
        line_index = 0

        while line_index < len(lines):
            item = lines[line_index]
            stripped = item.strip()

            if stripped.startswith("Records for UID "):
                uid = stripped.replace("Records for UID", "", 1).split(':', 1)[0].strip()
                username = resolve_username(uid, username_cache)
                result['user'] = username
                user = username

            elif stripped.startswith('#') and stripped.endswith(':'):
                btm_index = stripped.replace("#", "").replace(":", "").strip()
                if btm_index.isdigit():
                    last_btm_index = int(btm_index)
                    # We need to subtract 1 because of the UUID split
                    result['btm_index'] = uid+" - "+str((last_btm_index - 1))

            elif stripped.startswith("Name:"):
                name = stripped.replace("Name:", "", 1).replace("(null)", "").strip()
                if name != "":
                    result['name'] = name

            elif stripped.startswith("Developer Name:"):
                developer_name = stripped.replace("Developer Name:", "", 1).replace("(null)", "").strip()
                if developer_name != "":
                    result['developer_name'] = developer_name

            elif stripped.startswith("URL:"):
                url = stripped.replace("URL:", "", 1).replace("(null)", "").replace("file://", "").strip()
                if url != "":
                    result['url'] = url

            elif stripped.startswith("Team Identifier:"):
                result['team_id'] = stripped.replace("Team Identifier:", "", 1).replace("(null)", "").strip()

            elif stripped.startswith("Assoc. Bundle IDs:"):
                result['assoc_bundle_id'] = stripped.replace("Assoc. Bundle IDs:", "", 1).replace("[", "").replace("]", "").strip()

            elif stripped.startswith("Type:"):
                result['type'] = stripped.replace("Type:", "", 1).replace("(null)", "").split('(')[0].strip().title()

            elif stripped.startswith("Identifier:"):
                result['identifier'] = stripped.replace("Identifier:", "", 1).strip()

            # Generation increments on use (e.g. launchd jobs) and is not shown in the UI.
            # Collecting it changes the plist hash and forces a full re-upload.
            # elif stripped.startswith("Generation:"):
            #     result['generation'] = stripped.replace("Generation:", "", 1).strip()

            elif stripped.startswith("Parent Identifier:"):
                result['parent_id'] = stripped.replace("Parent Identifier:", "", 1).strip()

            elif stripped.startswith("Executable Path:"):
                result['executable_path'] = stripped.replace("Executable Path:", "", 1).strip()

            elif stripped.startswith("Disposition:"):
                disposition = stripped.replace("Disposition:", "", 1).strip()
                result.update(parse_disposition_states(disposition))

            elif stripped.startswith("Embedded Item Identifiers:"):
                embedded_item_ids = []
                next_index = line_index + 1

                while next_index < len(lines):
                    embedded_line = lines[next_index].strip()
                    if not embedded_line:
                        break

                    embedded_parts = embedded_line.split(': ', 1)
                    if len(embedded_parts) != 2:
                        break

                    embedded_value = embedded_parts[1].strip()
                    if embedded_value:
                        embedded_item_ids.append(embedded_value)

                    next_index += 1

                if embedded_item_ids:
                    result['embedded_item_ids'] = "\n".join(embedded_item_ids)

                line_index = next_index
                continue

            line_index += 1

        # Only add if we have actual data
        if len(result) > 4:

            # # Skip if dumpped item is com.apple.PackageKit.DeferredInstallFixup
            # if 'embedded_item_ids' in result and result['embedded_item_ids'] == "com.apple.PackageKit.DeferredInstallFixup":
            #     pass
            # elif 'name' not in result and 'developer_name' not in result and 'embedded_item_ids' not in result and 'identifier' in result and result['identifier'] == "Unknown Developer":
            # Skip if empty entry
            if 'name' not in result and 'developer_name' not in result and 'embedded_item_ids' not in result and 'identifier' in result and result['identifier'] == "Unknown Developer":
                pass
            else:

                if 'btm_index' not in result:
                    result['btm_index'] = uid+" - "+str(last_btm_index)

                out.append(result)

    return out

def getDarwinVersion():
    """Returns the Darwin version."""
    # Catalina -> 10.15.7 -> 19.6.0 -> 19
    darwin_version_tuple = platform.release().split('.')
    return int(darwin_version_tuple[0]) 

def main():
    """Main"""

    # Check if macOS 11 (Darwin 20) or higher
    if getDarwinVersion() >= 20:
        result = stable_sort_background_items(get_background_items())
    else:
        # Background items are not supported on macOS 10.15 and older
        result = []

    # Write background items results to cache

    cachedir = '%s/cache' % os.path.dirname(os.path.realpath(__file__))
    output_plist = os.path.join(cachedir, 'background_items.plist')
    with open(output_plist, 'wb') as fp:
        plistlib.dump(result, fp, fmt=plistlib.FMT_XML)

if __name__ == "__main__":
    main()
