#!/usr/bin/env python3
"""
Test script for OpenWebUI integration.
This script verifies the basic structure and functionality.
"""

import os
import sys

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_structure():
    """Test that all required files exist."""
    required_files = [
        'custom_components/openwebui/__init__.py',
        'custom_components/openwebui/config_flow.py',
        'custom_components/openwebui/manifest.json',
        'custom_components/openwebui/voice_assistant.py',
        'custom_components/openwebui/conversation.py',
        'custom_components/openwebui/requirements.txt'
    ]
    
    print("Testing OpenWebUI Integration Structure...")
    all_good = True
    
    for file_path in required_files:
        if os.path.exists(file_path):
            print(f"✓ {file_path}")
        else:
            print(f"✗ {file_path} - MISSING")
            all_good = False
    
    if all_good:
        print("\n✅ All required files are present!")
        return True
    else:
        print("\n❌ Some files are missing!")
        return False

def test_manifest():
    """Test that manifest file has correct content."""
    try:
        import json
        
        with open('custom_components/openwebui/manifest.json', 'r') as f:
            manifest = json.load(f)
            
        required_fields = ['domain', 'name', 'version', 'config_flow', 'documentation']
        
        print("\nTesting manifest file...")
        for field in required_fields:
            if field in manifest:
                print(f"✓ {field}: {manifest[field]}")
            else:
                print(f"✗ {field}: MISSING")
                return False
                
        print("✅ Manifest file appears to be valid!")
        return True
        
    except Exception as e:
        print(f"❌ Error testing manifest: {e}")
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("OpenWebUI Integration Test")
    print("=" * 50)
    
    test1 = test_structure()
    test2 = test_manifest()
    
    print("\n" + "=" * 50)
    if test1 and test2:
        print("🎉 ALL TESTS PASSED! Integration structure looks good.")
    else:
        print("⚠️  Some tests failed. Please check the implementation.")
    print("=" * 50)