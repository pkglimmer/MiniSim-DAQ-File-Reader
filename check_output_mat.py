import scipy.io as sio
import numpy as np
import os
import argparse
import matplotlib.pyplot as plt

def format_value(val):
    """Helper to format values cleanly, handling numpy arrays and bytes."""
    if isinstance(val, (np.ndarray, list)):
        val = np.squeeze(val)
        if val.size == 1:
            return val.item()
    if isinstance(val, bytes):
        return val.decode('utf-8', errors='ignore')
    return val

def inspect_mat(filepath):
    if not os.path.exists(filepath):
        print(f"Error: File '{filepath}' not found.")
        return

    print(f"\n{'='*60}")
    print(f"INSPECTING: {filepath}")
    print(f"{'='*60}")

    try:
        # loadmat returns a dictionary
        mat = sio.loadmat(filepath, squeeze_me=True, struct_as_record=False)
    except Exception as e:
        print(f"Failed to load .mat file: {e}")
        return

    # 1. INSPECT METADATA (daqInfo)
    # The previous script saved 'daqInfo' as a dictionary/struct
    if 'daqInfo' in mat:
        print(f"\n[{' METADATA (daqInfo) ':^58}]")
        print(f"{'-'*60}")
        
        # In scipy.io, structs loaded with struct_as_record=False become objects
        # We can access fields via dot notation or __dict__
        info = mat['daqInfo']
        
        # Check if it's a mat_struct object or standard dict
        if hasattr(info, '_fieldnames'):
            fields = info._fieldnames
            for field in fields:
                val = getattr(info, field)
                # Clean up binary strings if necessary
                if isinstance(val, str): val = val.strip()
                print(f"{field:<15} : {val}")
        else:
             print("daqInfo found, but structure is unexpected.")

    # 2. INSPECT DATA SIGNALS (elemData)
    if 'elemData' in mat:
        data_struct = mat['elemData']
        
        print(f"\n[{' DATA SIGNALS (elemData) ':^58}]")
        print(f"{'-'*60}")
        print(f"{'VARIABLE NAME':<35} | {'SHAPE':<12} | {'TYPE':<8} | {'STATS (Min / Mean / Max)'}")
        print(f"{'-'*60}")

        # Get list of attributes (fields) in the data structure
        if hasattr(data_struct, '_fieldnames'):
            field_names = sorted(data_struct._fieldnames)
            
            for name in field_names:
                data = getattr(data_struct, name)
                
                # Basic properties
                shape_str = str(data.shape) if hasattr(data, 'shape') else "N/A"
                dtype_str = str(data.dtype) if hasattr(data, 'dtype') else type(data).__name__

                # Calculate stats for numeric arrays
                stats = ""
                if isinstance(data, np.ndarray) and np.issubdtype(data.dtype, np.number):
                    if data.size > 0:
                        d_min = np.min(data)
                        d_max = np.max(data)
                        d_mean = np.mean(data)
                        stats = f"{d_min:.2f} / {d_mean:.2f} / {d_max:.2f}"
                    else:
                        stats = "[Empty]"
                elif isinstance(data, np.ndarray):
                    # Handle non-numeric (likely strings/char arrays)
                    if data.size > 0:
                        flat = data.flatten()
                        preview = str(flat[0])[:20]
                        stats = f"Preview: {preview}..."
                
                print(f"{name:<35} | {shape_str:<12} | {dtype_str:<8} | {stats}")
        else:
            print("elemData is not a standard struct.")

    # 3. INSPECT FRAMES (elemFrames)
    if 'elemFrames' in mat:
        frames = mat['elemFrames']
        print(f"\n[{' FRAMES INFO ':^58}]")
        print(f"{'-'*60}")
        if hasattr(frames, 'count'):
            total_count = np.sum(getattr(frames, 'count'))
            print(f"Total Data Packets Processed: {total_count}")
        if hasattr(frames, 'frame'):
             f_arr = getattr(frames, 'frame')
             print(f"Frame Indices: {f_arr.shape} (Start: {f_arr[0]}, End: {f_arr[-1]})")

    print(f"\n{'='*60}\n")

    # 4. VISUALIZE DATA
    plot_variables(mat)

def plot_variables(mat_data):
    """Plots specific variables if they exist in the loaded mat data."""
    if 'elemData' not in mat_data:
        return

    data_struct = mat_data['elemData']
    
    # Variables to plot
    vars_to_plot = [
        'VDS_Veh_Speed',
        'CFS_Brake_Pedal_Force',
        'CFS_Brake_Pedal_Position',
        'VDS_Steering_Wheel_Angle',
        'CFS_Accelerator_Pedal_Position',
        'CIS_Auxiliary_Buttons',  # Button 1 is the left wheel button, and button 2 is the right wheel button for driver response
        'CIS_Turn_Signal',
        'SCC_Eval_Overall_SDLP',  # Standard deviation of OV lane position
        'SCC_LogStreams'  # Scenario set values
    ]

    # Check which variables exist
    existing_vars = []
    if hasattr(data_struct, '_fieldnames'):
        for var in vars_to_plot:
            if var in data_struct._fieldnames:
                existing_vars.append(var)
    
    if not existing_vars:
        print("No target variables found for visualization.")
        return

    print(f"Plotting variables: {', '.join(existing_vars)}")

    # Create subplots
    num_vars = len(existing_vars)
    fig, axes = plt.subplots(num_vars, 1, figsize=(12, 3 * num_vars), sharex=True)
    
    if num_vars == 1:
        axes = [axes]

    for ax, var_name in zip(axes, existing_vars):
        data = getattr(data_struct, var_name)
        
        # Handle scalar values or 0-d arrays resulting from squeeze_me=True
        if not isinstance(data, np.ndarray) or data.ndim == 0:
            data = np.atleast_1d(data)
        
        if data.ndim == 1:
            print(var_name)
            ax.plot(data, label=var_name)
        elif data.ndim == 2:
            # Plot each column
            for i in range(data.shape[1]):
                ax.plot(data[:, i], label=f"Ch {i}", alpha=0.7, linewidth=1)
            ax.legend(loc='upper right', fontsize='x-small', ncol=2)
        
        ax.set_title(var_name)
        ax.set_ylabel("Value")
        ax.grid(True, alpha=0.3)

    axes[-1].set_xlabel("Sample Index")
    plt.tight_layout()
    plt.savefig('minisim_vars_plot_json.png')
    print("Plot saved to minisim_vars_plot_json.png")
    plt.show()
    plt.savefig('minisim_vars_plot.png')

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspect content of a .mat file generated by DAQ converter.")
    parser.add_argument("file", nargs='?', default="output.mat", help="Path to .mat file (default: output.mat)")
    args = parser.parse_args()
    
    inspect_mat(args.file)