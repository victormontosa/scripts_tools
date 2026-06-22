import nibabel as nib
import numpy as np
import os
import csv

base_path = "D:/Descargas/Nueva"

# Obtener lista de carpetas de pacientes dentro del path
patient_ids = [d for d in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, d))]


all_volumes = []

for patient_id in patient_ids:
    try:
        
        seg_path_1 = os.path.join(base_path, patient_id, "results", "mni", "Segmentation.nii.gz")
        seg_path_2 = os.path.join(base_path, patient_id, "results", "mni", "nCET_Segmentation.nii.gz")
        nonzero_mask_path = os.path.join(base_path, patient_id, "results", "mni", "BrainExtractionMask.nii.gz")

        if not (os.path.exists(seg_path_1) and os.path.exists(seg_path_2) and os.path.exists(nonzero_mask_path)):
            print(f" Archivos faltantes para el paciente {patient_id}, omitiendo...")
            continue

        seg_nii_1 = nib.load(seg_path_1)
        seg_data_1 = seg_nii_1.get_fdata()

        labels_1 = {
            "Necrosis_volume": 1,
            "ET_volume": 3,
            "Edema_volume": 2
        }

        volumes = {}
        for label_name, label_value in labels_1.items():
            volumes[label_name] = np.sum(seg_data_1 == label_value)

        seg_nii_2 = nib.load(seg_path_2)
        seg_data_2 = seg_nii_2.get_fdata()

        labels_2 = {
            "nCET_volume": 1,
            "Vasogenic_edema_volume": 2
        }

        for label_name, label_value in labels_2.items():
            volumes[label_name] = np.sum(seg_data_2 == label_value)

        nonzero_mask_nii = nib.load(nonzero_mask_path)
        nonzero_mask_data = nonzero_mask_nii.get_fdata()
        brain_volume = np.sum(nonzero_mask_data == 1)
        volumes["Brain_volume"] = brain_volume

        normalized_volumes = {
            key + "_normalized": value / brain_volume if brain_volume > 0 else 0
            for key, value in volumes.items() if key != "Brain_volume"
        }

        volumes.update(normalized_volumes)
        volumes["Patient_ID"] = patient_id

        all_volumes.append(volumes)

    except Exception as e:
        print(f" Error procesando el paciente {patient_id}: {e}")

# Obtener todas las claves posibles (columnas)
all_keys = set()
for vol in all_volumes:
    all_keys.update(vol.keys())
all_keys = ["Patient_ID"] + sorted(k for k in all_keys if k != "Patient_ID")

# Ruta para guardar el CSV
output_csv = os.path.join(base_path, "volumetries.csv")

# Guardar resultados en CSV manualmente
with open(output_csv, mode='w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=all_keys)
    writer.writeheader()
    for row in all_volumes:
        writer.writerow(row)

print(f" Volúmenes guardados en {output_csv}")



# import nibabel as nib
# import numpy as np
# # import pandas as pd
# import os

# # Ruta base donde están los pacientes
# base_path = "/home/vicmonm5/CPTACGBMOK"

# # Obtener lista de carpetas de pacientes dentro del path
# patient_ids = [d for d in os.listdir(base_path) if os.path.isdir(os.path.join(base_path, d))]


# all_volumes = []

# for patient_id in patient_ids:
#     try:
        
#         seg_path_1 = os.path.join(base_path, patient_id, "results", "mni", "Segmentation.nii.gz")
#         seg_path_2 = os.path.join(base_path, patient_id, "results", "mni", "nCET_Segmentation.nii.gz")
#         nonzero_mask_path = os.path.join(base_path, patient_id, "results", "mni", "BrainExtractionMask.nii.gz")

#         # Verificar si los archivos existen antes de procesar
#         if not (os.path.exists(seg_path_1) and os.path.exists(seg_path_2) and os.path.exists(nonzero_mask_path)):
#             print(f" Archivos faltantes para el paciente {patient_id}, omitiendo...")
#             continue

#         # Cargar la primera segmentación
#         seg_nii_1 = nib.load(seg_path_1)
#         seg_data_1 = seg_nii_1.get_fdata()
#         voxel_spacing = seg_nii_1.header.get_zooms()
#         # voxel_volume = np.prod(voxel_spacing)  # mm³ por voxel

        
#         labels_1 = {
#             "Necrosis_volume": 1,
#             "ET_volume": 4,
#             "Edema_volume": 2
#         }

#         # Calcular volúmenes de la segmentación clásica
#         volumes = {}
#         for label_name, label_value in labels_1.items():
#             volume_mm3 = np.sum(seg_data_1 == label_value) #* voxel_volume
#             volumes[label_name] = volume_mm3

#         # Cargar la nCET seg
#         seg_nii_2 = nib.load(seg_path_2)
#         seg_data_2 = seg_nii_2.get_fdata()

#         # Definir etiquetas de la nCET seg
#         labels_2 = {
#             "nCET_volume": 1,
#             "Vasogenic_edema_volume": 2
#         }

        
#         for label_name, label_value in labels_2.items():
#             volume_mm3 = np.sum(seg_data_2 == label_value) #* voxel_volume
#             volumes[label_name] = volume_mm3

#         # Cargar la máscara NonZeroMask
#         nonzero_mask_nii = nib.load(nonzero_mask_path)
#         nonzero_mask_data = nonzero_mask_nii.get_fdata()

#         # Calcular el volumen cerebral (NonZeroMask, etiqueta = 1)
#         brain_volume = np.sum(nonzero_mask_data == 1) #* voxel_volume
#         volumes["Brain_volume"] = brain_volume

#         # Normalizar los volúmenes dividiéndolos por el volumen cerebral
#         normalized_volumes = {key + "_normalized": value / brain_volume if brain_volume > 0 else 0 for key, value in volumes.items() if key != "Brain_volume"}

#         # Unir los volúmenes absolutos y normalizados
#         volumes.update(normalized_volumes)

#         # Agregar ID del paciente
#         volumes["Patient_ID"] = patient_id

#         # Guardar en la lista de resultados
#         all_volumes.append(volumes)

#     except Exception as e:
#         print(f" Error procesando el paciente {patient_id}: {e}")

# # Crear DataFrame con todos los pacientes
# df_all_1 = pd.DataFrame(all_volumes)

# # Reorganizar columnas para que el ID esté primero
# cols = ["Patient_ID"] + [col for col in df_all_1.columns if col != "Patient_ID"]
# df_all_1 = df_all_1[cols]

# df_all_1.to_pickle(os.path.join(base_path, 'volumetries.pkl'))

# df_all_1

