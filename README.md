# improved-diffusion

## Env
python 3.8

# Usage

This section of the README walks through how to train and sample from a model.

## Installation

Clone this repository and navigate to it in your terminal.

You can install all dependencies directly using:
```bash
pip install -r requirements.txt
```

Alternatively, you can install the package in editable mode, which will also automatically install all dependencies:
```bash
pip install -e .
```

### Distributed Training (Optional)
If you need to run multi-GPU distributed training using MPI, you will need to install `mpi4py`.
- **Windows**: You must first install [MS-MPI](https://learn.microsoft.com/en-us/message-passing-interface/microsoft-mpi). Once MS-MPI is installed, you can install the dependency via:
  ```bash
  pip install -e .[mpi]
  ```
- **Linux/macOS**: You can install it via:
  ```bash
  pip install mpi4py
  ```
