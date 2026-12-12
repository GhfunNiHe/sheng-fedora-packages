#!/usr/bin/env bash
set -euo pipefail

# Follow marble-deb-packages' rolling archive upload through gh release.
tag=${1:?Usage: publish-release.sh TAG COMPONENT ARTIFACTS}
component=${2:?A component is required}
artifacts=${3:?An artifacts directory is required}
repo=${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is required}
sha=${GITHUB_SHA:?GITHUB_SHA is required}
run_id=${GITHUB_RUN_ID:?GITHUB_RUN_ID is required}
attempt=${GITHUB_RUN_ATTEMPT:?GITHUB_RUN_ATTEMPT is required}
server=${GITHUB_SERVER_URL:-https://github.com}
: "${GH_TOKEN:?GH_TOKEN is required}"

case "$tag" in fedora-44-rpm|fedora-45-rpm|fedora-rawhide-rpm) ;; *) exit 1 ;; esac
case "$component" in rpm|kernel) ;; *) exit 1 ;; esac

component_asset() {
    # Include legacy boot images so the cleanup removes them from releases.
    case "$component:$1" in
        rpm:kernel-*|*:*.src.rpm) return 1 ;;
        rpm:*.rpm|kernel:kernel-*.rpm|kernel:boot_*.img) return 0 ;;
        *) return 1 ;;
    esac
}

files=()
declare -A names=()
while IFS= read -r -d '' path; do
    name=${path##*/}
    component_asset "$name" || continue
    [[ -z ${names[$name]+x} ]] || { echo "Duplicate artifact: $name" >&2; exit 1; }
    names[$name]=1
    files+=("$path")
done < <(find "$artifacts" -type f -print0 | sort -z)
((${#files[@]})) || { echo "No $component artifacts under $artifacts" >&2; exit 1; }

release=$(gh release view "$tag" --repo "$repo" --json assets,body 2>/dev/null) || {
    version=${tag#fedora-}
    version=${version%-rpm}
    flags=()
    [[ $version != rawhide ]] || flags+=(--prerelease)
    gh release create "$tag" --repo "$repo" --target "$sha" \
        --title "Fedora $version RPMs" --latest=false \
        --notes "Rolling archive of Fedora $version device and kernel packages." "${flags[@]}"
    release=$(gh release view "$tag" --repo "$repo" --json assets,body)
}

previous=$(jq -r --arg component "$component" \
    '.body | capture("<!-- sheng-ci:" + $component + ":start (?<record>[^\\n]*) -->").record' <<< "$release")
if [[ -n $previous ]]; then
    previous_run=$(jq -r '.run_id' <<< "$previous")
    previous_attempt=$(jq -r '.run_attempt' <<< "$previous")
    if ((run_id < previous_run || (run_id == previous_run && attempt <= previous_attempt))); then
        echo "Skipping $component: this release already has this run or a newer run."
        exit 0
    fi
fi

current_sha=$(gh api "repos/$repo/git/ref/tags/$tag" --jq '.object.sha')
comparison=identical
if [[ $current_sha != "$sha" ]]; then
    comparison=$(gh api "repos/$repo/compare/$current_sha...$sha" --jq '.status')
    case "$comparison" in
        ahead|behind) ;;
        *) echo "Source $sha diverges from $tag" >&2; exit 1 ;;
    esac
fi

# Use the actual basenames as the download links, without asset labels.
gh release upload "$tag" "${files[@]}" --repo "$repo" --clobber

# Remove superseded versions of this component, preserving the other one.
while IFS= read -r old; do
    component_asset "$old" || continue
    [[ -z ${names[$old]+x} ]] || continue
    gh release delete-asset "$tag" "$old" --repo "$repo" --yes
done < <(jq -r '.assets[].name' <<< "$release")

if [[ $comparison == ahead ]]; then
    gh api --method PATCH "repos/$repo/git/refs/tags/$tag" -f sha="$sha" -F force=true >/dev/null
fi

record=$(jq -cn --arg sha "$sha" --argjson run "$run_id" --argjson attempt "$attempt" \
    '{sha: $sha, run_id: $run, run_attempt: $attempt}')
heading='RPM packages'
[[ $component != kernel ]] || heading='Kernel packages'
section=$(cat <<EOF
<!-- sheng-ci:$component:start $record -->
### $heading

- Source: [\`$sha\`]($server/$repo/commit/$sha)
- Build: [run $run_id, attempt $attempt]($server/$repo/actions/runs/$run_id/attempts/$attempt)
<!-- sheng-ci:$component:end -->
EOF
)
notes=$(mktemp)
trap 'rm -f "$notes"' EXIT
jq -r --arg component "$component" --arg section "$section" '
    .body as $body |
    "<!-- sheng-ci:" + $component + ":start [^\\n]* -->.*?<!-- sheng-ci:" + $component + ":end -->" as $pattern |
    if $body | test($pattern; "m") then $body | sub($pattern; $section; "m")
    else $body + "\n\n" + $section + "\n" end
' <<< "$release" > "$notes"
gh release edit "$tag" --repo "$repo" --notes-file "$notes" --latest=false
echo "Published ${#files[@]} $component files to $repo@$tag"
