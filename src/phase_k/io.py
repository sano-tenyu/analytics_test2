"""K CSV reads retain IEEE precision and consistent mixed horizon labels."""
from model_comparison.io import write_csv
from model_comparison.io import read_csv as _read_csv


def read_csv(path,**kwargs):
    kwargs.setdefault('low_memory',False)
    return _read_csv(path,**kwargs)
