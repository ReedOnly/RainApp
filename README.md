# RainApp
App for calculating total precipitation so far this year for places in Norway,
using data from [Frost](https://frost.met.no) (MET Norway).

## Usage
Get a Frost client ID at https://frost.met.no/auth/requestCredentials.html, then:

```sh
pip install -r requirements.txt
export FROST_CLIENT_ID=your-client-id
python rainapp.py
```

The stations are listed in `STATIONS` in `rainapp.py`. `rainApp.ipynb` uses the
same module if you prefer Jupyter.

Run the tests with `pip install -r requirements-dev.txt` and `pytest`. They use saved
Frost responses in `tests/fixtures/`, so they need no client ID or network. GitHub
Actions runs them on every push to `master` and on pull requests.

## Development plan:
- Implement webserver to run in the Browser
- Let the user interactively select year, timerange and places


## Contribution
Contributions are welcome!
