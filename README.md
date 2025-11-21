# DaqConverter 

Python3 code for parsing, saving and visualizing MiniSim output `.daq` files. 

### Summary

Utility for reading binary ".daq" files in the minisim data-acquisition format and exporting their contents to MATLAB (.mat) or JSON (.json). Preserves metadata, element headers, variable sampling rates (including variable-rate channels), and frame indices.

### Quick command examples

Run conversions from the command line:
```
python read_minisim_daq.py -daq_path /path/to/file.daq -o /path/to/out.mat
python read_minisim_daq.py -daq_path input.daq -v VarA VarB
```

### Visualization and Inspection

Inspect the converted data and generate summary plots of key variables (e.g., speed, brake force, steering angle).

- `check_output_mat.py` — Inspects and plots data from a .mat file.
  ```
  python check_output_mat.py output.mat
  ```

**Recommendation:** The `.mat` format is recommended for 10min+ of minisim data. Outputing JSON is implemented in the code but has unknown issues.

### Key features

- Read DAQ file metadata (title, date, subject, run, frequency, numentries).
- Parse element headers (name, units, number of values, sample rate, type).
- Read per-frame element data including variable-rate elements.
- Export to MATLAB (.mat) via scipy.io.savemat with orientation handling.
- Export to JSON with NumPy-compatible serialization.
- Command-line wrapper for one-step conversion.
- Optionally extract a subset of variables.

### Primary classes and methods

- `daq_meta(fid)` — Read and return file-level metadata.
- `init_header()` — Create an empty element header template.
- `init_frame()` — Create a frame-collection template.
- `init_data(header, elemlist=None)` — Initialize data storage for elements.
- `append_header(fid, header)` — Read and append a single element header.
- `append_data(fid, header, frame, data, varlist=None)` — Read one element's frame data.
- `read_file(filename, elemlist=None)` — High-level reader; returns parsed structure.
- `convert_file_to_json(daqdata, output_filename)` — Serialize parsed data to JSON.
- `convert_file_to_mat(daqdata, output_filename)` — Convert to NumPy arrays and save as .mat.
- `process(input_file, output_file=None, var_list=None)` — Convenience wrapper to read and write.

### Notes, assumptions

- Assumes the specific binary layout used by source DAQ files (fixed-width ASCII fields, native endianness as used by struct.unpack). Adjust struct formats if endianness differs.
- Data type mapping is limited to known type codes; extend mappings if new types are encountered.
- `append_data` uses Python-level loops to collect samples; very large files may require more efficient, vectorized reads (e.g., NumPy.frombuffer).
- The reader attempts fault-tolerance but corrupted/truncated files can yield partial results or exceptions.

### Return values and side-effects

- `read_file` returns a nested dictionary (daqdata) containing:
    - `daqInfo` — file metadata
    - `elemInfo` — element header info
    - `elemFrames` — frame codes/counts
    - `elemData` — collected element data
- `convert_file_to_json` and `convert_file_to_mat` write files to disk and report success.
- `process` orchestrates read → convert based on arguments and output extension.

### Example (programmatic, if you only want to read subset of variables)

```
daqdata = converter.read_file('example.daq', elemlist=['Speed','Yaw'])
converter.convert_file_to_mat(daqdata, 'example.mat')
```

