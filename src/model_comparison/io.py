"""Round-trip CSV precision for prediction differences and rank correlations."""
from pathlib import Path
import pandas as pd


def write_csv(frame,folder,name):
    path=Path(folder)/(name+".csv");tmp=path.with_suffix(".tmp")
    frame.to_csv(tmp,index=False,float_format="%.17g")
    tmp.replace(path)


def read_csv(path,**kwargs):
    kwargs.setdefault("float_precision","round_trip")
    return pd.read_csv(path,**kwargs)
