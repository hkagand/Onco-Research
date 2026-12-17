"""Convert a DICOM series locally and return only its NIfTI volume."""
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

LIMIT = 512 * 1024 * 1024
PACKAGED = Path(__file__).resolve().parent.parent / "Onco_Runtime/dicom/dcm2niix"


def copy_limited(source, target, size):
    remaining = size
    with target.open("wb") as stream:
        while remaining:
            chunk = source.read(min(1024 * 1024, remaining))
            if not chunk:
                raise ValueError("Görüntü yüklemesi tamamlanmadı.")
            stream.write(chunk)
            remaining -= len(chunk)


def convert(source, length):
    executable = str(PACKAGED) if PACKAGED.is_file() else shutil.which("dcm2niix")
    if not executable:
        raise RuntimeError("DICOM dönüştürücü bulunamadı. Uygulama paketini tamamen çıkarın.")
    with tempfile.TemporaryDirectory(prefix="onco-dicom-") as temporary:
        root = Path(temporary)
        incoming, output = root / "dicom", root / "nifti"
        incoming.mkdir()
        output.mkdir()
        upload = root / "upload"
        copy_limited(source, upload, length)
        if zipfile.is_zipfile(upload):
            with zipfile.ZipFile(upload) as archive:
                files = [entry for entry in archive.infolist() if not entry.is_dir()
                         and not PurePosixPath(entry.filename).name.startswith(".")
                         and "__MACOSX" not in PurePosixPath(entry.filename).parts]
                if not files or len(files) > 5000 or sum(e.file_size for e in files) > LIMIT:
                    raise ValueError("ZIP dosyası tek bir MR serisi ve en fazla 512 MiB içermeli.")
                for index, entry in enumerate(files):
                    with archive.open(entry) as member:
                        copy_limited(member, incoming / f"{index}.dcm", entry.file_size)
        else:
            upload.replace(incoming / "image.dcm")
        subprocess.run([executable, "-b", "n", "-z", "y", "-f", "series_%s",
                        "-o", str(output), str(incoming)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120, check=False)
        volumes = list(output.glob("*.nii.gz"))
        if len(volumes) != 1:
            raise ValueError("Tek bir 3B seri açılamadı. DICOM serisini ayrı bir ZIP olarak yükleyin.")
        if volumes[0].stat().st_size > LIMIT:
            raise ValueError("Dönüştürülen görüntü çok büyük.")
        return volumes[0].read_bytes()
