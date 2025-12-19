from twinspec_data_twin.simulate.simulate_giwaxs import simulate_giwaxs
from twinspec_data_twin.utils.path_resolver import lakehouse_root

root = lakehouse_root()

instrument_state = {
  "dataset": {
    "id": "pndi2odt2_cb_35c",
    "lakehouse": {
      "giwaxs2d_core_path": "raw/literature/giwaxs_2d_core/PNDI2ODT2_Tang2022_macromolecules/PNDI2ODT2_Tang2022_CB_35C_65nm_spincoat_giwaxs_core.csv"
    }
  },
  "geometry": {"ai_deg": 0.12},
  "acquisition": {"exposure_s": 1, "frames": 1, "binning": 1}
}

res = simulate_giwaxs(instrument_state, root=root)
print(res["provenance"]["simId"], res["metrics"].get("clip_lo"), len(res["pattern2d"]["pixels"]))