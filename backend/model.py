"""
Test Model Wrapper for RL Agent
Loads and uses the trained DQN model for traffic signal control
"""
import os
import numpy as np

try:
    import tensorflow as tf
    from tensorflow import keras
    TF_AVAILABLE = True
except ImportError:
    print("⚠️ TensorFlow not available. Model will not load.")
    TF_AVAILABLE = False


class TestModel:
    """
    Wrapper for trained Deep Q-Network model.
    Handles model loading and prediction for traffic signal control.
    """
    
    def __init__(self, input_dim: int = 80, model_path: str = None):
        """
        Initialize model wrapper.
        
        Args:
            input_dim: Input dimension (80 for state vector)
            model_path: Path to model directory or .h5 file
        """
        self.input_dim = input_dim
        self.model = None
        
        if not TF_AVAILABLE:
            print("⚠️ TensorFlow not available. Model cannot be loaded.")
            return
        
        # Determine model file path
        if model_path is None:
            model_path = os.path.join(os.path.dirname(__file__), 'trained_model.h5')
        elif os.path.isdir(model_path):
            model_path = os.path.join(model_path, 'trained_model.h5')
        
        # Load model
        if os.path.exists(model_path):
            try:
                self.model = keras.models.load_model(model_path)
                print(f"✅ Model loaded from: {model_path}")
                print(f"   Input shape: {self.model.input_shape}")
                print(f"   Output shape: {self.model.output_shape}")
            except Exception as e:
                print(f"❌ Failed to load model from {model_path}: {e}")
        else:
            print(f"⚠️ Model file not found: {model_path}")
    
    def predict_one(self, state: np.ndarray) -> np.ndarray:
        """
        Predict Q-values for a single state.
        
        Args:
            state: State vector (80-dimensional)
            
        Returns:
            Q-values for each action (4-dimensional for 4 actions)
        """
        if self.model is None:
            # Fallback: return uniform Q-values
            return np.array([0.25, 0.25, 0.25, 0.25])
        
        try:
            # Ensure state is the right shape
            if len(state.shape) == 1:
                state = state.reshape(1, -1)
            
            # Predict
            q_values = self.model.predict(state, verbose=0)
            
            # Return first row (since we only have one state)
            return q_values[0]
            
        except Exception as e:
            print(f"⚠️ Prediction error: {e}")
            # Fallback: return uniform Q-values
            return np.array([0.25, 0.25, 0.25, 0.25])
    
    def predict_batch(self, states: np.ndarray) -> np.ndarray:
        """
        Predict Q-values for a batch of states.
        
        Args:
            states: Batch of state vectors (batch_size, 80)
            
        Returns:
            Q-values for each state (batch_size, 4)
        """
        if self.model is None:
            # Fallback: return uniform Q-values
            batch_size = states.shape[0]
            return np.full((batch_size, 4), 0.25)
        
        try:
            q_values = self.model.predict(states, verbose=0)
            return q_values
        except Exception as e:
            print(f"⚠️ Batch prediction error: {e}")
            batch_size = states.shape[0]
            return np.full((batch_size, 4), 0.25)
