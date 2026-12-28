# Python Virtual Environment
A virtual environment (venv) is a self-contained folder that holds its own Python interpreter link and its own set of installed packages, separate from the system Python and from other projects.

What's inside .venv/

.venv/
├── bin/            # python, pip, activate, plus any CLI tools you install
├── lib/python3.x/site-packages/   # packages installed into this venv
└── pyvenv.cfg      # points to the base Python it was created from

The shell needs to source this folder before running python, this **must** be run on any shell before running anything in this project - ``source .venv/bin/activate``