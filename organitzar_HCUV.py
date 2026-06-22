#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Uso:
    python organitzar_HCUV.py /ruta/a/tu/carpeta

Qué hace:
- Renombra los archivos de cada subcarpeta con números 1,2,3... (conservando la extensión).
- Mueve T1, T1c, T2, Flair y la carpeta que empieza por DSC/ a 'Dicoms_originales'.
- Renombra la carpeta restante a 'All_dicoms'.
- Anonimiza todos los DICOMs encontrados (en ambas carpetas) con un método principal y,
  si falla, con un método de respaldo más tolerante.
- Genera 'Dicoms_originales.zip' y 'All_dicoms.zip'.
- Muestra un comando 'scp' listo para copiar al NAS.

Notas:
- El script asume que en la ruta indicada existen exactamente las carpetas descritas:
  T1, T1c, T2, Flair, una que empieza por DSC y una sexta (apellido).
- Se ha corregido el error "Dataset items must be 'DataElement' instances" al asignar UIDs.
  Ahora se usan setters seguros que crean DataElements cuando faltan.
- Se añadió un método de anonimización de respaldo que recorre secuencias y asigna
  valores vacíos/UIDs nuevos sin escribir objetos no válidos en el dataset.
"""

import argparse
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Iterable, List, Dict, Tuple, Optional

try:
    import pydicom
    from pydicom.uid import generate_uid
    from pydicom.tag import Tag
    from pydicom.dataelem import DataElement
    from pydicom.valuerep import PersonName
except ImportError as e:
    print("ERROR: falta 'pydicom'. Instálalo con: pip install pydicom", file=sys.stderr)
    sys.exit(1)


EXPECTED_EXACT = {"T1", "T1c", "T2", "Flair"}

# Tags usados
TAG_STUDY_UID = Tag(0x0020, 0x000D)
TAG_SERIES_UID = Tag(0x0020, 0x000E)
TAG_SOP_UID = Tag(0x0008, 0x0018)
TAG_FOR_UID = Tag(0x0020, 0x0052)  # FrameOfReferenceUID
TAG_MEDIA_SOP_UID = Tag(0x0002, 0x0003)


def is_dicom_file(path: Path) -> bool:
    """Comprueba de forma segura si parece DICOM (sin depender de extensión)."""
    try:
        with path.open("rb") as f:
            header = f.read(132)
        if len(header) >= 132 and header[128:132] == b"DICM":
            return True
    except Exception:
        return False
    try:
        pydicom.dcmread(str(path), stop_before_pixels=True, force=True)
        return True
    except Exception:
        return False


# === Utilidades seguras para escritura de elementos ===

def _set_text_safe(ds: pydicom.dataset.Dataset, tag: Tag, value: str = "") -> None:
    """Asigna texto en un tag si existe o lo crea con VR razonable."""
    try:
        if tag in ds:
            ds[tag].value = value
        else:
            vr_guess = 'PN' if tag == Tag(0x0010, 0x0010) else 'LO'
            ds.add_new(tag, vr_guess, value)
    except Exception:
        try:
            if tag in ds:
                del ds[tag]
        except Exception:
            pass


def _set_uid_value(ds_or_meta: pydicom.dataset.Dataset, tag: Tag, value: str) -> None:
    """Setea un UID concreto con VR 'UI' de forma segura."""
    try:
        if tag in ds_or_meta:
            try:
                ds_or_meta[tag].VR = 'UI'
            except Exception:
                pass
            ds_or_meta[tag].value = value
        else:
            ds_or_meta.add_new(tag, 'UI', value)
    except Exception:
        try:
            if tag in ds_or_meta:
                del ds_or_meta[tag]
        except Exception:
            pass


def _blank_date_time_safe(ds: pydicom.dataset.Dataset, t: Tag) -> None:
    try:
        if t in ds:
            ds[t].value = ""  # DA/TM/DT aceptan vacío
    except Exception:
        try:
            if t in ds:
                del ds[t]
        except Exception:
            pass


# === Construcción de mapas de UIDs (CONSISTENTES) ===

def collect_dicom_paths(roots: List[Path]) -> List[Path]:
    paths = []
    for r in roots:
        if not r.exists():
            continue
        for p in r.rglob("*"):
            if p.is_file() and is_dicom_file(p):
                paths.append(p)
    return paths


def build_uid_maps(paths: List[Path]) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str]]:
    """Escanea todos los DICOMs y construye mapas old→new de StudyUID, SeriesUID y FrameOfReferenceUID."""
    study_map: Dict[str, str] = {}
    series_map: Dict[str, str] = {}
    for_map: Dict[str, str] = {}

    for path in paths:
        try:
            ds = pydicom.dcmread(str(path), stop_before_pixels=True, force=True)
        except Exception:
            continue

        old_study = str(ds.get(TAG_STUDY_UID, "")) or ""
        old_series = str(ds.get(TAG_SERIES_UID, "")) or ""
        old_for = str(ds.get(TAG_FOR_UID, "")) or ""

        if old_study and old_study not in study_map:
            study_map[old_study] = generate_uid()
        if old_series and old_series not in series_map:
            series_map[old_series] = generate_uid()
        if old_for and old_for not in for_map:
            for_map[old_for] = generate_uid()

    return study_map, series_map, for_map


# === Anonimizadores ===

def anonymize_dataset_primary(
    ds: pydicom.dataset.FileDataset,
    study_map: Dict[str, str],
    series_map: Dict[str, str],
    for_map: Dict[str, str],
) -> None:
    """Anonimización principal con mapas de UIDs CONSISTENTES."""
    # elimina tags privados
    ds.remove_private_tags()

    # Limpieza de campos de texto comunes (no tocamos SeriesNumber/InstanceNumber)
    to_blank = [
        Tag(0x0010, 0x0010),  # PatientName
        Tag(0x0010, 0x0020),  # PatientID
        Tag(0x0010, 0x0030),  # PatientBirthDate
        Tag(0x0010, 0x0040),  # PatientSex
        Tag(0x0008, 0x0080),  # InstitutionName
        Tag(0x0008, 0x0090),  # ReferringPhysicianName
        Tag(0x0008, 0x1010),  # StationName
        Tag(0x0008, 0x1070),  # OperatorsName
        Tag(0x0008, 0x0081),  # InstitutionAddress
        Tag(0x0010, 0x1000),  # OtherPatientIDs
        Tag(0x0010, 0x1001),  # OtherPatientNames
        Tag(0x0010, 0x2154),  # PatientTelephoneNumbers
        Tag(0x0010, 0x1040),  # PatientAddress
        Tag(0x0010, 0x2160),  # EthnicGroup
        Tag(0x0010, 0x2000),  # MedicalAlerts
        Tag(0x0010, 0x2110),  # Allergies
        Tag(0x0008, 0x1048),  # PhysiciansOfRecord
        Tag(0x0008, 0x1050),  # PerformingPhysicianName
        Tag(0x0008, 0x1060),  # NameOfPhysiciansReadingStudy
        Tag(0x0008, 0x1030),  # StudyDescription (opcional)
        Tag(0x0008, 0x103E),  # SeriesDescription (opcional)
        Tag(0x0018, 0x1030),  # ProtocolName (opcional)
    ]
    for t in to_blank:
        _set_text_safe(ds, t, "")

    # fechas/horas sensibles
    for t in [
        Tag(0x0008, 0x0020),  # StudyDate
        Tag(0x0008, 0x0021),  # SeriesDate
        Tag(0x0008, 0x0022),  # AcquisitionDate
        Tag(0x0008, 0x0023),  # ContentDate
        Tag(0x0008, 0x0030),  # StudyTime
        Tag(0x0008, 0x0031),  # SeriesTime
        Tag(0x0008, 0x0032),  # AcquisitionTime
        Tag(0x0008, 0x0033),  # ContentTime
    ]:
        _blank_date_time_safe(ds, t)

    # === Mapear UIDs de estudio/serie y FrameOfReference PARA NO ROMPER SERIES ===
    old_study = str(ds.get(TAG_STUDY_UID, "")) or ""
    old_series = str(ds.get(TAG_SERIES_UID, "")) or ""
    old_for = str(ds.get(TAG_FOR_UID, "")) or ""

    if old_study:
        new_study = study_map.get(old_study, generate_uid())
        _set_uid_value(ds, TAG_STUDY_UID, new_study)
    else:
        # si faltaba, generamos uno nuevo (puede fragmentar, pero es raro que falte)
        _set_uid_value(ds, TAG_STUDY_UID, generate_uid())

    if old_series:
        new_series = series_map.get(old_series, generate_uid())
        _set_uid_value(ds, TAG_SERIES_UID, new_series)
    else:
        _set_uid_value(ds, TAG_SERIES_UID, generate_uid())

    if old_for:
        new_for = for_map.get(old_for, generate_uid())
        _set_uid_value(ds, TAG_FOR_UID, new_for)
    # si no existe FrameOfReferenceUID no forzamos su creación (no es obligatorio)

    # SOPInstanceUID NUEVO por archivo
    new_sop = generate_uid()
    _set_uid_value(ds, TAG_SOP_UID, new_sop)

    # Sincronizar file_meta.MediaStorageSOPInstanceUID con SOPInstanceUID
    if getattr(ds, 'file_meta', None) is not None:
        _set_uid_value(ds.file_meta, TAG_MEDIA_SOP_UID, new_sop)


# VRs de texto comunes para la limpieza recursiva
_TEXT_VRS = {"PN", "LO", "LT", "SH", "ST", "UT"}


def anonymize_dataset_fallback(
    ds: pydicom.dataset.FileDataset,
    study_map: Dict[str, str],
    series_map: Dict[str, str],
    for_map: Dict[str, str],
) -> None:
    """Método de respaldo más tolerante, respetando mapas de UIDs para no romper series."""
    try:
        ds.remove_private_tags()
    except Exception:
        pass

    def _recurse(dset: pydicom.dataset.Dataset):
        for elem in list(dset):
            tag_num = elem.tag
            try:
                if elem.VR == 'SQ':
                    for item in elem.value:
                        if isinstance(item, pydicom.dataset.Dataset):
                            _recurse(item)
                else:
                    if elem.VR in _TEXT_VRS:
                        elem.value = ""
                    elif elem.VR in {"DA", "TM", "DT"}:
                        elem.value = ""
                    # No tocamos SeriesNumber/InstanceNumber
            except Exception:
                try:
                    del dset[tag_num]
                except Exception:
                    pass

    _recurse(ds)

    # Aplicar mapas de UIDs (igual que en primary)
    old_study = str(ds.get(TAG_STUDY_UID, "")) or ""
    old_series = str(ds.get(TAG_SERIES_UID, "")) or ""
    old_for = str(ds.get(TAG_FOR_UID, "")) or ""

    _set_uid_value(ds, TAG_STUDY_UID, study_map.get(old_study, generate_uid()) if old_study else generate_uid())
    _set_uid_value(ds, TAG_SERIES_UID, series_map.get(old_series, generate_uid()) if old_series else generate_uid())
    if old_for:
        _set_uid_value(ds, TAG_FOR_UID, for_map.get(old_for, generate_uid()))

    new_sop = generate_uid()
    _set_uid_value(ds, TAG_SOP_UID, new_sop)

    if getattr(ds, 'file_meta', None) is not None:
        _set_uid_value(ds.file_meta, TAG_MEDIA_SOP_UID, new_sop)


def anonymize_dicoms_in_tree(root: Path, study_map: Dict[str, str], series_map: Dict[str, str], for_map: Dict[str, str]) -> int:
    """Anonimiza todos los ficheros DICOM en el árbol de 'root'. Devuelve contador."""
    count = 0
    for path in root.rglob("*"):
        if path.is_file() and is_dicom_file(path):
            try:
                ds = pydicom.dcmread(str(path), force=True)
                try:
                    anonymize_dataset_primary(ds, study_map, series_map, for_map)
                except Exception as e1:
                    print(f"[AVISO] Anonimización principal falló en {path}: {e1}. Probando método de respaldo...", file=sys.stderr)
                    # Releer limpio y aplicar fallback
                    ds = pydicom.dcmread(str(path), force=True)
                    anonymize_dataset_fallback(ds, study_map, series_map, for_map)
                ds.save_as(str(path))
                count += 1
            except Exception as e:
                print(f"[AVISO] No se pudo anonimizar {path}: {e}", file=sys.stderr)
    return count


def renumber_files_in_folder(folder: Path) -> None:
    """Renombra todos los archivos en 'folder' a 1,2,3,... conservando extensión."""
    files = sorted([p for p in folder.iterdir() if p.is_file()])
    digits = len(str(len(files))) if files else 1
    for idx, f in enumerate(files, start=1):
        new_name = f"{idx:0{digits}d}{f.suffix}"
        target = folder / new_name
        if target.exists() and target != f:
            base = f"{idx:0{digits}d}"
            target = folder / f"{base}_ren{f.suffix}"
        f.rename(target)


def zipdir(dirpath: Path, zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file in dirpath.rglob("*"):
            if file.is_file():
                zf.write(file, file.relative_to(dirpath))


def main():
    parser = argparse.ArgumentParser(description="Organiza y anonimiza dicoms.")
    parser.add_argument("root", type=str, help="Ruta base que contiene las carpetas (T1, T1c, T2, Flair, DSC*, apellido)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not root.exists() or not root.is_dir():
        print(f"ERROR: ruta inválida: {root}", file=sys.stderr)
        sys.exit(2)

    # Identificar subcarpetas directas
    subs = [p for p in root.iterdir() if p.is_dir()]
    if len(subs) < 6:
        print(f"AVISO: se esperaban al menos 6 subcarpetas, encontradas {len(subs)}.", file=sys.stderr)

    # encuentra la carpeta DSC*
    dsc_folders = [p for p in subs if p.name.lower().startswith("dsc")]
    if not dsc_folders:
        print("ERROR: no se encontró carpeta que empiece por 'DSC'.", file=sys.stderr)
        sys.exit(3)
    if len(dsc_folders) > 1:
        print("AVISO: hay varias carpetas que empiezan por 'DSC'. Se tomará la primera.", file=sys.stderr)
    dsc_folder = dsc_folders[0]

    # exactas esperadas
    exact_map = {name: None for name in EXPECTED_EXACT}
    for p in subs:
        if p.name in exact_map:
            exact_map[p.name] = p

    missing = [k for k, v in exact_map.items() if v is None]
    if missing:
        print(f"AVISO: faltan carpetas esperadas: {missing}", file=sys.stderr)

    # la carpeta "apellido" (restante)
    known = set([dsc_folder, *[v for v in exact_map.values() if v is not None]])
    remaining = [p for p in subs if p not in known]
    if not remaining:
        print("ERROR: no se encontró la carpeta restante (apellido).", file=sys.stderr)
        sys.exit(4)
    if len(remaining) > 1:
        print("AVISO: hay más de una carpeta no reconocida; se tomará la primera como 'All_dicoms'.", file=sys.stderr)
    surname_folder = remaining[0]

    dicoms_originales = root / "Dicoms_originales"
    all_dicoms = root / "All_dicoms"

    # crear contenedores destino
    dicoms_originales.mkdir(exist_ok=True)

    # 1) renombrar archivos dentro de todas las subcarpetas actuales
    for folder in subs:
        try:
            renumber_files_in_folder(folder)
            # también renumerar sub-subcarpetas (si existen)
            for subsub in folder.rglob("*"):
                if subsub.is_dir():
                    renumber_files_in_folder(subsub)
        except Exception as e:
            print(f"[AVISO] Fallo al renombrar en {folder}: {e}", file=sys.stderr)

    # 2) mover T1, T1c, T2, Flair y DSC* a Dicoms_originales
    to_move: List[Path] = [dsc_folder] + [v for v in exact_map.values() if v is not None]
    for src in to_move:
        if not src or not src.exists():
            continue
        dest = dicoms_originales / src.name
        if dest.exists():
            dest = dicoms_originales / f"{src.name}_dup"
        shutil.move(str(src), str(dest))

    # 3) renombrar la carpeta restante a All_dicoms
    if all_dicoms.exists():
        tmp = root / "All_dicoms_old"
        if tmp.exists():
            shutil.rmtree(tmp)
        shutil.move(str(all_dicoms), str(tmp))
    shutil.move(str(surname_folder), str(all_dicoms))

    # === 3.5) PRE–ESCANEO para mapas de UIDs en AMBOS árboles antes de anonimizar ===
    all_dicom_paths = collect_dicom_paths([dicoms_originales, all_dicoms])
    study_map, series_map, for_map = build_uid_maps(all_dicom_paths)
    if not study_map and not series_map:
        print("[AVISO] No se detectaron UIDs de estudio/serie en el pre–escaneo; se generarán sobre la marcha.", file=sys.stderr)

    # 4) anonimizar todos los dicoms (en ambos destinos)
    print("Anonimizando DICOMs, esto puede tardar según el volumen...", file=sys.stderr)
    count1 = anonymize_dicoms_in_tree(dicoms_originales, study_map, series_map, for_map)
    count2 = anonymize_dicoms_in_tree(all_dicoms, study_map, series_map, for_map)
    print(f"Anonimizados {count1 + count2} ficheros DICOM.", file=sys.stderr)

    # 5) crear zips
    zip1 = root / "Dicoms_originales.zip"
    zip2 = root / "All_dicoms.zip"
    if zip1.exists():
        zip1.unlink()
    if zip2.exists():
        zip2.unlink()

    print("Creando ZIPs...", file=sys.stderr)
    zipdir(dicoms_originales, zip1)
    zipdir(all_dicoms, zip2)

    # 6) mensaje con comando scp
    nas_user_host = "vicmonm5@nasmtsimaging.itaca.upv.es"
    nas_path = "/volume1/datasets/AEMPS/HCUV"
    print("\n=== Comando para subir los ZIP al NAS (copiar/pegar) ===")
    print(f'scp -P 222 "{zip1}" "{zip2}" {nas_user_host}:"{nas_path}"')
    print("\nAlternativa con rsync (muestra progreso y resume en caso de corte):")
    print(f'rsync -av --progress -e "ssh -p 222" "{zip1}" "{zip2}" {nas_user_host}:"{nas_path}"')


if __name__ == "__main__":
    main()