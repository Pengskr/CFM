from setuptools import setup

setup(
    name="DiffRP-IDDPM",
    py_modules=["improved_diffusion"],
    install_requires=[
        "blobfile>=1.0.5",
        "torch",
        "tqdm",
        "torchvision",
        "numpy",
        "matplotlib",
        "opencv-python",
        "Pillow",
        "einops",
        "torchcfm",
        "torchdiffeq",
    ],
    extras_require={
        "mpi": ["mpi4py"],
    },
)
