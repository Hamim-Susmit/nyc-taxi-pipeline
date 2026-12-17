from unittest.mock import patch
import pytest
from scripts.ingest_raw_data import run_ingest

def test_http_failure_stops_ingest():
    with patch('scripts.ingest_raw_data.requests.get') as get, patch('scripts.ingest_raw_data.psycopg2.connect') as connect:
        get.return_value.raise_for_status.side_effect = RuntimeError('HTTP failure')
        with pytest.raises(RuntimeError):
            run_ingest()
        connect.assert_not_called()
