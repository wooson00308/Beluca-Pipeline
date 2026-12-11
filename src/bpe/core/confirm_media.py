"""컨펌 창용 재료 찾기 — 샷 폴더에서 원본·편집본·버전 영상을 찾는다 (읽기만).

외주 납품 모양(``comp/v002/<샷>_comp_v002.mov``)과 내부 모양
(``comp/devl/renders/<샷>_comp_v017.mov``)을 둘 다 본다. 기존 ``nk_finder`` 의
찾기 규칙(RV 열기·업로드가 같이 씀)은 건드리지 않는다.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

VIDEO_EXTS = (".mov", ".mp4", ".mxf", ".mkv", ".m4v")
_VERSION_RE = re.compile(r"[_.\-]v(\d{2,4})(?=[_.\-]|$)", re.IGNORECASE)
_VERSION_DIR_RE = re.compile(r"^v(\d{2,4})$", re.IGNORECASE)
_LUT_RE = re.compile(r"[_.\-]lut(?=[_.\-]|$)", re.IGNORECASE)
_TASK_SUBDIRS = ("devl/renders", "renders", "devl/review", "review", "")
_TASK_DIRS = ("comp", "precomp")  # 이름만으로 아는 작업 폴더
_SHOT_MARKS = ("plate", "edit")  # 샷 폴더라면 있는 폴더
_CLIMB = 6


class VersionMovie(NamedTuple):
    version: int
    path: Path
    has_lut_baked: bool

    @property
    def label(self) -> str:
        return f"v{self.version:03d}"


class ShotMedia(NamedTuple):
    shot_root: Optional[Path]
    current: Optional[VersionMovie]
    previous: Optional[VersionMovie]
    versions: List[VersionMovie]
    org: Optional[Path]
    edit: Optional[Path]


def parse_version(name: str) -> Optional[int]:
    """파일·폴더 이름의 마지막 ``v###`` 번호."""
    found = _VERSION_RE.findall(Path(name).stem if "." in name else name)
    if not found:
        m = _VERSION_DIR_RE.match(name)
        return int(m.group(1)) if m else None
    return int(found[-1])


def is_lut_baked(name: str) -> bool:
    """이름에 ``_lut`` 가 붙은(룩업이 이미 입혀진) 영상인가."""
    return bool(_LUT_RE.search(Path(name).stem))


def twin_version_key(code: str) -> str:
    """같은 판의 쌍둥이(``_v003`` 과 ``_v003_lut``)를 한 묶음으로 보는 이름 — ``_lut`` 를 뗀 소문자.

    확장자가 붙어 온 이름(``…_v003.mov``)은 확장자도 뗀다.
    """
    name = (code or "").strip()
    for ext in (".mov", ".mp4", ".mxf", ".m4v"):
        if name.lower().endswith(ext):
            name = name[: -len(ext)]
            break
    return _LUT_RE.sub("", name).lower()


def _strip_ext(name: str) -> str:
    low = name.lower()
    for ext in VIDEO_EXTS:
        if low.endswith(ext):
            return name[: -len(ext)]
    return name


def version_stem(name: str) -> str:
    """버전 번호와 ``_lut`` 를 뗀 이름 줄기(소문자) — ``x_ai_v002_lut.mov`` → ``x_ai``.

    번호가 없으면 확장자만 뗀 소문자 이름.
    """
    base = _LUT_RE.sub("", _strip_ext((name or "").strip()))
    found = list(_VERSION_RE.finditer(base))
    if found:
        base = base[: found[-1].start()]
    return base.lower()


def task_token_from_version(code: str) -> str:
    """버전 이름에서 작업 이름 토막을 읽는다 — ``ep12_s050_0040_ai_v002`` → ``ai``.

    마지막 ``_v###`` 바로 앞 토막이 영문자로만 되어 있을 때만 쓴다(샷 번호 ``0140`` 같은
    것은 버림). 못 읽으면 빈 글.
    """
    token = version_stem(code).rsplit("_", 1)[-1] if "_" in version_stem(code) else ""
    return token if token.isascii() and token.isalpha() else ""


def task_folder(shot_root: Path, name: str) -> Path:
    """샷 폴더 아래 작업 폴더 — 이름의 대소문자가 달라도(``AI``·``ai``) 실제 폴더를 찾는다.

    없으면 ``shot_root / name`` 을 그대로 돌려준다.
    """
    exact = shot_root / name
    try:
        if exact.is_dir():
            return exact
        want = name.lower()
        for d in shot_root.iterdir():
            if d.is_dir() and d.name.lower() == want:
                return d
    except OSError:
        pass
    return exact


def shot_root_from_movie(movie: Path) -> Optional[Path]:
    """작업본 경로에서 샷 폴더를 찾는다.

    ``comp``·``precomp`` 폴더의 부모가 샷 폴더다. 작업 폴더 이름이 다르면(프로젝트마다
    다름) 위로 올라가며 ``plate`` 나 ``edit`` 폴더가 있는 곳을 샷 폴더로 본다.
    """
    parts = movie.parts
    for i in range(len(parts) - 1, 0, -1):
        if parts[i].lower() in _TASK_DIRS:
            return Path(*parts[:i])
    folder = movie.parent
    for _ in range(_CLIMB):
        if folder.parent == folder:
            break
        folder = folder.parent
        try:
            if any((folder / mark).is_dir() for mark in _SHOT_MARKS):
                return folder
        except OSError:
            break
    return None


def task_dir_of(movie: Path, shot_root: Path) -> str:
    """샷 폴더 바로 아래의 작업 폴더 이름(``comp``·``precomp`` …). 모르면 ``comp``."""
    try:
        rel = movie.relative_to(shot_root).parts
    except ValueError:
        return "comp"
    return rel[0] if len(rel) > 1 else "comp"


def _videos_in(folder: Path) -> List[Path]:
    try:
        return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
    except OSError:
        return []


def _version_dirs(folder: Path) -> List[Path]:
    """``v###`` 하위 폴더 — 번호 큰 것부터."""
    try:
        dirs = [d for d in folder.iterdir() if d.is_dir() and _VERSION_DIR_RE.match(d.name)]
    except OSError:
        return []
    return sorted(dirs, key=lambda d: int(d.name[1:]), reverse=True)


def find_versions(
    shot_root: Path, task_dir: str = "comp", stem: Optional[str] = None
) -> List[VersionMovie]:
    """샷의 작업 폴더(*task_dir*) 버전 영상 — 번호 순. 같은 번호는 룩업 안 입힌 것을 우선한다.

    *stem* 을 주면 이름 줄기(:func:`version_stem`)가 같은 영상만 센다.
    """
    best: Dict[int, VersionMovie] = {}

    def offer(path: Path, version: Optional[int]) -> None:
        if version is None:
            return
        if stem is not None and version_stem(path.name) != stem:
            return
        cand = VersionMovie(version, path, is_lut_baked(path.name))
        cur = best.get(version)
        if cur is None or (cur.has_lut_baked and not cand.has_lut_baked):
            best[version] = cand

    for p, dir_version in _task_videos(shot_root / task_dir):
        offer(p, parse_version(p.name) or dir_version)
    return [best[k] for k in sorted(best)]


def _task_videos(base: Path) -> List[Tuple[Path, Optional[int]]]:
    """작업 폴더의 영상 전부 — (경로, 버전 폴더에서 읽은 번호)."""
    out: List[Tuple[Path, Optional[int]]] = []
    for rel in _TASK_SUBDIRS:
        out.extend((p, None) for p in _videos_in(base / rel if rel else base))
    for vdir in _version_dirs(base):
        dir_version = parse_version(vdir.name)
        out.extend((p, dir_version) for p in _videos_in(vdir))
    return out


def usual_shot_root(server_root: str, project_folder: str, shot_code: str) -> Optional[Path]:
    """샷 폴더가 늘 있는 자리(``<서버>/<프로젝트>/04_sq/<ep>/<샷>``). 그 자리에 없으면 ``None``."""
    code = (shot_code or "").strip()
    if not server_root or not project_folder or "_" not in code:
        return None
    root = Path(server_root) / project_folder / "04_sq" / code.split("_")[0] / code
    try:
        return root if root.is_dir() else None
    except OSError:
        return None


def quick_version_movie(
    server_root: str,
    project_folder: str,
    shot_code: str,
    version_code: str,
    task_dirs: Sequence[str] = ("comp",),
) -> Optional[Path]:
    """샷 폴더가 늘 있는 자리에 있으면 그 버전 영상을 바로 찾는다.

    늘 있는 자리 = ``<서버>/<프로젝트>/04_sq/<ep>/<샷>``.
    서버 전체를 훑는 찾기는 몇 초가 걸려서, 먼저 이 지름길을 써 본다. 폴더가 그 자리에
    없거나 버전 이름과 같은 영상이 없으면 ``None`` — 그때는 넓게 찾는 쪽으로 넘어간다.
    """
    want = (version_code or "").strip().lower()
    root = usual_shot_root(server_root, project_folder, shot_code) if want else None
    if root is None:
        return None
    seen: List[str] = []
    for task in task_dirs:
        name = (task or "").strip()
        if not name or name.lower() in seen:
            continue
        seen.append(name.lower())
        for p, _dir_version in _task_videos(task_folder(root, name)):
            if p.stem.lower() == want:
                return p
    return None


def _subdirs(folder: Path) -> List[str]:
    try:
        return sorted(d.name for d in folder.iterdir() if d.is_dir())
    except OSError:
        return []


def _latest_in_versioned(
    folder: Path, subdirs: tuple, *, any_subdir: bool = False
) -> Optional[Path]:
    """``folder/v###[/sub]`` 에서 가장 최신 버전의 첫 영상. 없으면 ``folder`` 바로 아래.

    *subdirs* 는 먼저 볼 하위 폴더 이름(빈 글 = 버전 폴더 바로 아래). *any_subdir* 면
    거기에 없을 때 버전 폴더의 다른 하위 폴더도 이름순으로 찾아본다 — 프로젝트마다
    영상을 두는 폴더 이름(mov / hi / lo …)이 달라서다.
    """
    for vdir in _version_dirs(folder):
        names = list(subdirs)
        if any_subdir:
            names += [n for n in _subdirs(vdir) if n not in names]
        for sub in names:
            vids = _videos_in(vdir / sub) if sub else _videos_in(vdir)
            vids = [v for v in vids if not is_lut_baked(v.name)] or vids
            if vids:
                return vids[0]
    vids = _videos_in(folder)
    vids = [v for v in vids if not is_lut_baked(v.name)] or vids
    return vids[-1] if vids else None


def find_org(shot_root: Path) -> Optional[Path]:
    """원본 플레이트 영상. 최신 버전 폴더에서 ``mov`` → ``hi`` → 바로 아래 → ``lo`` → 그 밖의

    하위 폴더 순으로 찾고, 없으면 이전 버전, 그래도 없으면 ``plate/org`` 바로 아래.
    """
    return _latest_in_versioned(
        shot_root / "plate" / "org", ("mov", "hi", "", "lo"), any_subdir=True
    )


def find_edit(shot_root: Path) -> Optional[Path]:
    """편집본 영상: ``edit/v###`` → ``edit``."""
    return _latest_in_versioned(shot_root / "edit", ("",))


def shot_root_from_plate(plate: Path) -> Optional[Path]:
    """원본 영상 경로에서 샷 폴더를 찾는다 — ``plate`` 폴더의 부모."""
    parts = plate.parts
    for i in range(len(parts) - 1, 0, -1):
        if parts[i].lower() == "plate":
            return Path(*parts[:i])
    return None


def find_plate_media(plate: Path, shot_root: Optional[Path] = None) -> ShotMedia:
    """작업본이 아직 없는 샷(Annotation) — 원본을 「지금 보는 판」 자리에 놓고 편집본만 찾는다."""
    root = shot_root or shot_root_from_plate(plate)
    version = parse_version(plate.name)
    if version is None:
        for part in reversed(plate.parts[:-1]):
            m = _VERSION_DIR_RE.match(part)
            if m:
                version = int(m.group(1))
                break
    current = VersionMovie(version or 0, plate, False)
    edit = find_edit(root) if root is not None else None
    return ShotMedia(root, current, None, [current], None, edit)


def find_shot_media(current_movie: Path, shot_root: Optional[Path] = None) -> ShotMedia:
    """지금 보는 작업본에서 출발해 같은 샷의 재료를 모은다."""
    root = shot_root or shot_root_from_movie(current_movie)
    cur_version = parse_version(current_movie.name)
    if cur_version is None:
        cur_version = parse_version(current_movie.parent.name)
    current = VersionMovie(cur_version or 0, current_movie, is_lut_baked(current_movie.name))
    if root is None:
        return ShotMedia(None, current, None, [current], None, None)

    task = task_dir_of(current_movie, root)
    # comp·precomp 밖의 작업 폴더(예 AI)에는 다른 작업의 영상(_comp_v###)이 섞여 있기도 하다 —
    # 거기서는 지금 영상과 이름 줄기가 같은 것만 버전으로 센다.
    stem = None if task.lower() in _TASK_DIRS else version_stem(current_movie.name)
    versions = find_versions(root, task, stem)
    if not any(v.path == current_movie for v in versions):
        versions = [v for v in versions if v.version != current.version] + [current]
        versions.sort(key=lambda v: v.version)
    else:
        current = next(v for v in versions if v.path == current_movie)
    older = [v for v in versions if v.version < current.version]
    previous = older[-1] if older else None
    return ShotMedia(root, current, previous, versions, find_org(root), find_edit(root))


def older_versions(media: ShotMedia) -> List[VersionMovie]:
    """지금 보는 판보다 앞선 버전들 — 최신 먼저(이전버전 고르기 목록)."""
    if media.current is None:
        return []
    return [v for v in reversed(media.versions) if v.version < media.current.version]


def reference_sources(shot_root: Path) -> List[Tuple[str, Path]]:
    """다른 샷을 참고 그림으로 쓸 때 고를 수 있는 영상들 — (이름, 파일). 최신 작업본이 맨 앞."""
    out: List[Tuple[str, Path]] = []
    for task in _TASK_DIRS:
        versions = find_versions(shot_root, task)
        if versions:
            out.append((f"{task} {versions[-1].label}", versions[-1].path))
    org = find_org(shot_root)
    if org is not None:
        out.append(("ORG plate", org))
    edit = find_edit(shot_root)
    if edit is not None:
        out.append(("edit", edit))
    return out
