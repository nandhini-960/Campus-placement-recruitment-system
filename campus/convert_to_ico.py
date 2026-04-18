from PIL import Image
import os

# Input and output file paths
input_file = 'campus_app.ico.png'  # Your current file
output_file = 'campus_app.ico'      # Desired output

try:
    # Check if input file exists
    if not os.path.exists(input_file):
        print(f"❌ Error: Could not find '{input_file}'")
        print(f"Current directory: {os.getcwd()}")
        print("Files in current directory:")
        for file in os.listdir('.'):
            print(f"  - {file}")
    else:
        # Open and convert the image
        print(f"📂 Opening {input_file}...")
        img = Image.open(input_file)
        
        # Display image info
        print(f"✅ Image opened successfully")
        print(f"   Size: {img.size[0]} x {img.size[1]} pixels")
        print(f"   Format: {img.format}")
        print(f"   Mode: {img.mode}")
        
        # Save as ICO with multiple sizes for better compatibility
        print(f"\n💾 Saving as {output_file}...")
        
        # Common icon sizes
        icon_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        
        # Resize and save
        img.save(output_file, format='ICO', sizes=icon_sizes)
        
        # Verify the output
        if os.path.exists(output_file):
            file_size = os.path.getsize(output_file)
            print(f"✅ Conversion successful!")
            print(f"   Output file: {output_file}")
            print(f"   File size: {file_size:,} bytes")
            print(f"   Location: {os.path.abspath(output_file)}")
        else:
            print("❌ Error: Output file was not created")
            
except Exception as e:
    print(f"❌ An error occurred: {str(e)}")
    print("\nTroubleshooting tips:")
    print("1. Make sure the file 'campus_app.ico.png' exists in D:\\campus")
    print("2. Check if the file is a valid PNG image")
    print("3. Try opening the PNG file in an image viewer to verify it's not corrupted")