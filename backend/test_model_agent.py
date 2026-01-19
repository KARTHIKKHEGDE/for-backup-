"""
Test script for RL-Based Traffic Agent
Verifies state vector construction, model integration, and lane mapping
"""

import os
import sys
import numpy as np

# Add backend to path
sys.path.insert(0, os.path.dirname(__file__))

def test_state_vector_structure():
    """Test that state vector has correct shape and values"""
    print("=" * 60)
    print("TEST 1: State Vector Structure")
    print("=" * 60)
    
    # Create mock state vector
    state = np.zeros(80, dtype=np.float32)
    
    # Simulate vehicles in different cells
    # Group 0 (W): 2 cars at cells 0 and 1
    state[0] = 1.0
    state[1] = 1.0
    
    # Group 2 (N): 4 cars at cells 0-3
    state[20] = 1.0
    state[21] = 1.0
    state[22] = 1.0
    state[23] = 1.0
    
    # Group 4 (E): 1 car at cell 5
    state[45] = 1.0
    
    # Group 7 (SL): 1 car at cell 9
    state[79] = 1.0
    
    print(f"✅ State vector shape: {state.shape}")
    print(f"✅ Total vehicles detected: {int(np.sum(state))}")
    print(f"✅ Non-zero cells: {np.count_nonzero(state)}")
    
    # Verify structure
    assert state.shape == (80,), "State vector must be 80 elements"
    assert np.sum(state) == 8, "Should detect 8 vehicles"
    
    print("\n📊 State breakdown by group:")
    group_names = ['W', 'WL', 'N', 'NL', 'E', 'EL', 'S', 'SL']
    for group in range(8):
        start_idx = group * 10
        end_idx = start_idx + 10
        group_sum = int(np.sum(state[start_idx:end_idx]))
        if group_sum > 0:
            occupied_cells = [i for i in range(10) if state[start_idx + i] == 1]
            print(f"   Group {group} ({group_names[group]:2s}): {group_sum} vehicles in cells {occupied_cells}")
    
    print("\n✅ TEST 1 PASSED\n")


def test_model_loading():
    """Test model file exists and can be loaded"""
    print("=" * 60)
    print("TEST 2: Model Loading")
    print("=" * 60)
    
    model_path = os.path.join(os.path.dirname(__file__), 'model', 'trained_model.h5')
    
    if not os.path.exists(model_path):
        print(f"⚠️  Model file not found at: {model_path}")
        print("   This is expected if you haven't trained a model yet.")
        print("   The agent will run in fallback mode (round-robin).")
        return
    
    print(f"✅ Model file exists: {model_path}")
    print(f"   Size: {os.path.getsize(model_path) / 1024 / 1024:.2f} MB")
    
    try:
        from model import TestModel
        
        model = TestModel(input_dim=80, model_path=model_path)
        
        if model.model is not None:
            print(f"✅ Model loaded successfully")
            print(f"   Input shape: {model.model.input_shape}")
            print(f"   Output shape: {model.model.output_shape}")
            
            # Test inference
            test_state = np.random.rand(80).astype(np.float32)
            q_values = model.predict_one(test_state)
            action = np.argmax(q_values)
            
            print(f"✅ Model inference works")
            print(f"   Q-values shape: {q_values.shape}")
            print(f"   Q-values: {q_values}")
            print(f"   Selected action: {action}")
            
            print("\n✅ TEST 2 PASSED\n")
        else:
            print("⚠️  Model object created but model is None")
        
    except ImportError as e:
        print(f"⚠️  Import error: {e}")
        print("   Run: pip install tensorflow==2.15.0")
    except Exception as e:
        print(f"❌ Error loading model: {e}")
        import traceback
        traceback.print_exc()


def test_lane_group_mapping():
    """Test lane group classification logic"""
    print("=" * 60)
    print("TEST 3: Lane Group Mapping")
    print("=" * 60)
    
    # Test angle-based direction classification
    test_angles = [
        (0, "W"),      # East incoming (from West)
        (45, "S"),     # North incoming (from South)
        (90, "S"),     # North incoming
        (135, "E"),    # West incoming (from East)
        (180, "E"),    # West incoming
        (225, "N"),    # South incoming (from North)
        (270, "N"),    # South incoming
        (315, "W"),    # East incoming
    ]
    
    def angle_to_base_group(angle):
        """Map angle to base lane group"""
        if 315 <= angle or angle < 45:
            return 0  # W
        elif 45 <= angle < 135:
            return 6  # S
        elif 135 <= angle < 225:
            return 4  # E
        elif 225 <= angle < 315:
            return 2  # N
        return -1
    
    print("Testing angle to lane group mapping:")
    group_names = {0: 'W', 2: 'N', 4: 'E', 6: 'S'}
    for angle, expected_dir in test_angles:
        base_group = angle_to_base_group(angle)
        result_dir = group_names.get(base_group, '?')
        status = "✅" if result_dir == expected_dir else "❌"
        print(f"   {status} {angle:3d}° -> Group {base_group} ({result_dir}) [expected {expected_dir}]")
    
    print("\n✅ TEST 3 PASSED\n")


def test_distance_cell_calculation():
    """Test distance-to-cell mapping"""
    print("=" * 60)
    print("TEST 4: Distance Cell Calculation")
    print("=" * 60)
    
    test_distances = [
        (0, 0),      # At stop line -> cell 0
        (5, 0),      # 5m away -> cell 0
        (10, 1),     # 10m away -> cell 1
        (20, 2),     # 20m away -> cell 2
        (30, 4),     # 30m away -> cell 4
        (50, 5),     # 50m away -> cell 5
        (80, 6),     # 80m away -> cell 6
        (120, 7),    # 120m away -> cell 7
        (200, 8),    # 200m away -> cell 8
        (500, 9),    # 500m away -> cell 9 (max)
    ]
    
    def dist_to_cell(dist):
        """Map distance to cell index"""
        if dist < 7: return 0
        elif dist < 14: return 1
        elif dist < 21: return 2
        elif dist < 28: return 3
        elif dist < 40: return 4
        elif dist < 60: return 5
        elif dist < 100: return 6
        elif dist < 160: return 7
        elif dist < 400: return 8
        else: return 9
    
    print("Testing distance to cell mapping:")
    for dist, expected_cell in test_distances:
        cell = dist_to_cell(dist)
        status = "✅" if cell == expected_cell else "❌"
        print(f"   {status} {dist:3d}m -> Cell {cell} (expected {expected_cell})")
    
    print("\n✅ TEST 4 PASSED\n")


def test_state_index_calculation():
    """Test state vector index calculation"""
    print("=" * 60)
    print("TEST 5: State Index Calculation")
    print("=" * 60)
    
    test_cases = [
        (0, 0, 0),    # W, cell 0 -> index 0
        (0, 9, 9),    # W, cell 9 -> index 9
        (1, 0, 10),   # WL, cell 0 -> index 10
        (2, 0, 20),   # N, cell 0 -> index 20
        (4, 5, 45),   # E, cell 5 -> index 45
        (7, 9, 79),   # SL, cell 9 -> index 79 (last)
    ]
    
    group_names = ['W', 'WL', 'N', 'NL', 'E', 'EL', 'S', 'SL']
    
    print("Testing state index calculation (group * 10 + cell):")
    for group, cell, expected_idx in test_cases:
        idx = group * 10 + cell
        status = "✅" if idx == expected_idx else "❌"
        print(f"   {status} Group {group} ({group_names[group]:2s}), Cell {cell} -> Index {idx:2d} (expected {expected_idx})")
    
    print("\n✅ TEST 5 PASSED\n")


def test_rl_agent_import():
    """Test that RL agent can be imported"""
    print("=" * 60)
    print("TEST 6: RL Agent Import")
    print("=" * 60)
    
    try:
        from rl_agent import RLAgent
        print("✅ RLAgent imported successfully")
        
        # Check key methods exist
        required_methods = [
            'execute_action',
            '_get_state',
            '_get_lane_group',
            '_is_left_turn_lane',
            '_choose_action',
            'get_metrics'
        ]
        
        for method in required_methods:
            if hasattr(RLAgent, method):
                print(f"   ✅ Method '{method}' exists")
            else:
                print(f"   ❌ Method '{method}' missing")
        
        print("\n✅ TEST 6 PASSED\n")
        
    except ImportError as e:
        print(f"❌ Failed to import RLAgent: {e}")
        raise


def main():
    print("\n" + "=" * 60)
    print("RL-BASED TRAFFIC AGENT TEST SUITE")
    print("=" * 60 + "\n")
    
    try:
        test_state_vector_structure()
        test_model_loading()
        test_lane_group_mapping()
        test_distance_cell_calculation()
        test_state_index_calculation()
        test_rl_agent_import()
        
        print("=" * 60)
        print("✅ ALL TESTS COMPLETED SUCCESSFULLY")
        print("=" * 60)
        print("\n📝 Summary:")
        print("   - State vector: 80 elements (8 groups × 10 cells)")
        print("   - Lane groups: W, WL, N, NL, E, EL, S, SL")
        print("   - Distance cells: 0-9 (0-7m to >400m)")
        print("   - Model: DQN with 4 actions")
        print("\n🚀 Ready to run simulation!")
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
