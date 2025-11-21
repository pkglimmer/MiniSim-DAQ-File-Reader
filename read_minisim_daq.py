import os
import sys
import argparse
from struct import unpack
from copy import copy
import numpy as np
import json
from scipy.io import savemat




class DaqConverter:
    def __init__(self):
        pass

    def daq_meta(self, fid):
        """Reads DAQ file metadata."""
        daq = {}
        # Python 3: read returns bytes, needs .hex() or decoding
        daq['magic'] = fid.read(4).hex()
        
        # Helper to clean binary strings
        def clean_str(b_str):
            return b_str.split(b'\x00')[0].decode('ascii', errors='ignore')

        daq['title'] = clean_str(fid.read(120))
        daq['date'] = clean_str(fid.read(27))
        daq['subject'] = clean_str(fid.read(128))
        daq['run'] = clean_str(fid.read(128))
        daq['runinst'] = clean_str(fid.read(129))
        daq['numentries'] = unpack('i', fid.read(4))[0]
        daq['frequency'] = unpack('i', fid.read(4))[0]
        return daq

    def init_header(self):
        header = {
            'id': [], 'numvalues': [], 'name': [], 
            'units': [], 'rate': [], 'type': [], 
            'varrateflag': [], 'bytes': []
        }
        return header

    def init_frame(self):
        frame = {'code': [], 'frame': [], 'count': []}
        return frame

    def init_data(self, header, elemlist=None):
        """Initializes data dictionary. If elemlist is None, grabs all variables."""
        data = {}
        for name in header['name']:
            if elemlist is None or not elemlist or name in elemlist:
                data[name] = []
        return data

    def append_header(self, fid, header):
        if not header['id']:
            header['id'] = [0]
        else:
            header['id'].append(header['id'][-1] + 1)
        
        numvalues = unpack('i', fid.read(4))[0]
        header['numvalues'].append(numvalues)
        
        # Decode binary strings for name and units
        name = fid.read(36).split(b'\x00')[0].decode('ascii', errors='ignore')
        units = fid.read(16).split(b'\x00')[0].decode('ascii', errors='ignore')
        
        header['name'].append(name)
        header['units'].append(units)
        
        rate = unpack('h', fid.read(2))[0]
        if rate == 65535:
            rate = -1
        header['rate'].append(rate)
        
        # Read dummy bytes
        _ = fid.read(2)
        
        # Type conversion
        type_val = chr(unpack('i', fid.read(4))[0])
        header['type'].append(type_val)
        header['varrateflag'].append(unpack('B', fid.read(1))[0])
        
        # Read post bytes
        _ = fid.read(3)

    def append_data(self, fid, header, frame, data, varlist=None):
        id_val = unpack('i', fid.read(4))[0]
        
        if header['varrateflag'][id_val] == 1:
            numitems = unpack('i', fid.read(4))[0]
        else:
            numitems = header['numvalues'][id_val]
            
        type_char = header['type'][id_val]
        
        size = 4 # Default for int/float
        if type_char in ['i', 'f']:
            size = 4
        elif type_char == 's':
            type_char = 'h'
            size = 2
        elif type_char == 'c':
            size = 1
            type_char = 'b' # signed char in struct format
        elif type_char == 'd':
            size = 8

        name = header['name'][id_val]
        
        # Read the data frame
        # Reading raw bytes then unpacking chunk by chunk
        # Note: the following loop can be slow in Python because it's not vectorized; 
        dataframe = []
        for _ in range(numitems):
            dataframe.append(unpack(type_char, fid.read(size))[0])

        # If no varlist provided (None), or name is in varlist, store it
        if varlist is None or not varlist or name in varlist:
            if not data[name]:
                # Create list of lists
                data[name] = [[] for _ in range(numitems)]
            
            for i in range(numitems):
                data[name][i].append(dataframe[i])
            
            if header['rate'][id_val] == -1:
                # Handle frame indexing
                frame_key = name + '_Frames'
                if frame_key not in data:
                    data[frame_key] = []
                data[frame_key].append(frame['frame'][-1])

    def read_file(self, filename, elemlist=None):
        if not os.path.exists(filename):
            raise FileNotFoundError(f"File not found: {filename}")

        print(f"Reading {filename}...")
        
        with open(filename, 'rb') as f:
            daqdata = {}
            daq = self.daq_meta(f)
            header = self.init_header()
            
            for _ in range(daq['numentries']):
                self.append_header(f, header)
            
            frame = self.init_frame()
            data = self.init_data(header, elemlist)
            
            while True:
                try:
                    chunk = f.read(4)
                    if len(chunk) < 4: break
                    code = unpack('i', chunk)[0]
                    frame['code'].append(code)
                except Exception:
                    break
                
                if frame['code'][-1] == -2:
                    break
                
                try:
                    frame['frame'].append(unpack('i', f.read(4))[0])
                    frame['count'].append(unpack('i', f.read(4))[0])
                    
                    for _ in range(frame['count'][-1]):
                        self.append_data(f, header, frame, data, elemlist)
                except Exception as e:
                    print(f"Error reading frame: {e}")
                    break

            data['Frames'] = frame['frame']
            daqdata['daqInfo'] = daq
            daqdata['elemInfo'] = header
            daqdata['elemFrames'] = frame
            daqdata['elemData'] = data
            
            return daqdata

    def convert_file_to_json(self, daqdata, output_filename):
        # Custom encoder to handle numpy types if present
        class NumpyEncoder(json.JSONEncoder):
            def default(self, obj):
                if isinstance(obj, (np.int_, np.intc, np.intp, np.int8,
                                    np.int16, np.int32, np.int64, np.uint8,
                                    np.uint16, np.uint32, np.uint64)):
                    return int(obj)
                elif isinstance(obj, (np.float_, np.float16, np.float32, np.float64)):
                    return float(obj)
                elif isinstance(obj, (np.ndarray,)):
                    return obj.tolist()
                return json.JSONEncoder.default(self, obj)

        with open(output_filename, 'w') as f:
            json.dump(daqdata, f, cls=NumpyEncoder)
        print(f"File saved as {output_filename}")

    def convert_file_to_mat(self, daqdata, output_filename):
        # Transpose arrays for MATLAB compatibility (Fortran order)
        for cell in daqdata['elemData']:
            try:
                # Check if it's a list before converting
                if isinstance(daqdata['elemData'][cell], list):
                     daqdata['elemData'][cell] = np.array(daqdata['elemData'][cell], order='F').transpose()
            except Exception as e:
                print(f"Warning converting {cell}: {e}")

        savemat(output_filename, daqdata, long_field_names=True, oned_as='column')
        print(f"File saved as {output_filename}")

    def process(self, input_file, output_file=None, var_list=None):
        data = self.read_file(input_file, var_list)
        
        if not output_file:
            output_file = os.path.splitext(input_file)[0] + '.mat'
            
        ext = os.path.splitext(output_file)[1].lower()
        if ext == '.json':
            self.convert_file_to_json(data, output_file)
        else:
            self.convert_file_to_mat(data, output_file)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert binary .daq files to .mat files (Python 3)")
    parser.add_argument("-daq_path", default='test.daq', help="Path to the input .daq file")
    parser.add_argument("-o", "--output", default='./output.mat', help="Path to the output file (.mat or .json) (default: output.mat)")
    parser.add_argument("-v", "--vars", nargs='+', help="List of specific variables to extract (optional). If omitted, extracts all.")

    args = parser.parse_args()

    converter = DaqConverter()
    try:
        converter.process(args.daq_path, args.output, args.vars)
    except Exception as e:
        print(f"An error occurred: {e}")