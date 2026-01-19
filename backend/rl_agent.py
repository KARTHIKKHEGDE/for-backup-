"""
RL-Based Traffic Signal Controller
Uses the trained Deep Q-Learning model for adaptive traffic control
"""
import os
import sys
import numpy as np
import traci
from typing import Dict, List, Tuple

# Add parent directory to path to import model
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

# Try to import the model
try:
    from model import TestModel
    MODEL_AVAILABLE = True
except ImportError:
    print("⚠️ TestModel not found. Agent will run in fallback mode.")
    MODEL_AVAILABLE = False


class RLAgent:
    """
    Reinforcement Learning agent for traffic signal control.
    Uses trained DQN model to make adaptive decisions based on traffic state.
    
    State Vector: 80 dimensions
    - 8 Lane Groups × 10 Distance Cells = 80 Inputs
    - Values: 1 if car present in cell, 0 if empty
    
    Lane Groups (0-7):
    0: W (West Inbound)
    1: WL (West Left-Turn)
    2: N (North Inbound)
    3: NL (North Left-Turn)
    4: E (East Inbound)
    5: EL (East Left-Turn)
    6: S (South Inbound)
    7: SL (South Left-Turn)
    
    Distance Cells (0-9):
    Cell 0: 0-7m (At the stop line)
    Cell 1: 7-14m
    Cell 2: 14-21m
    Cell 3: 21-28m
    Cell 4: 28-40m
    Cell 5: 40-60m
    Cell 6: 60-100m
    Cell 7: 100-160m
    Cell 8: 160-400m
    Cell 9: >400m (Far away)
    """
    
    # Phase codes based on SUMO network configuration
    PHASE_NS_GREEN = 0      # North-South straight
    PHASE_NS_YELLOW = 1
    PHASE_NSL_GREEN = 2     # North-South left turn
    PHASE_NSL_YELLOW = 3
    PHASE_EW_GREEN = 4      # East-West straight
    PHASE_EW_YELLOW = 5
    PHASE_EWL_GREEN = 6     # East-West left turn
    PHASE_EWL_YELLOW = 7
    
    def __init__(
        self,
        tls_id: str,
        model_path: str = None,
        num_states: int = 80,
        num_actions: int = 4,
        green_duration: int = 10,
        yellow_duration: int = 4
    ):
        """
        Initialize RL agent with trained model.
        
        Args:
            tls_id: Traffic light ID in SUMO
            model_path: Path to trained model directory
            num_states: State space dimension (80 for 8 lane groups × 10 cells)
            num_actions: Action space dimension (4 phases)
            green_duration: Duration of green phase in seconds
            yellow_duration: Duration of yellow phase in seconds
        """
        self.tls_id = tls_id
        self.num_states = num_states
        self.num_actions = num_actions
        self.green_duration = green_duration
        self.yellow_duration = yellow_duration
        
        # Set default model path if not provided
        if model_path is None:
            model_path = os.path.join(os.path.dirname(__file__), 'model')
        
        # Load trained model
        self.model = None
        if MODEL_AVAILABLE:
            try:
                self.model = TestModel(input_dim=num_states, model_path=model_path)
                print(f"✅ RL Model loaded for {tls_id}")
            except Exception as e:
                print(f"⚠️ Failed to load RL model: {e}")
        
        # State tracking
        self.current_phase = 0
        self.time_since_last_change = 0
        self.waiting_times = {}
        self.total_waiting_time = 0
        self.queue_length = 0
        
        # Performance metrics
        self.metrics = {
            'waiting_time': [],
            'queue_length': [],
            'throughput': 0,
            'phase_changes': 0,
            'decisions': []
        }
        
        # Initialize phase
        try:
            traci.trafficlight.setPhase(self.tls_id, self.current_phase)
        except:
            pass
        
        print(f"✅ RL Agent initialized: {tls_id}")
    
    def execute_action(self, current_time: float):
        """
        Execute one decision cycle (called by dual_simulation_manager).
        
        Args:
            current_time: Current simulation time in seconds
        """
        simulation_step = int(current_time)
        
        # Get current traffic state
        state = self._get_state()
        
        # Collect metrics
        self._collect_waiting_times()
        self.queue_length = self._get_queue_length()
        
        # Make decision every green_duration + yellow_duration seconds
        decision_interval = self.green_duration + self.yellow_duration
        
        if self.time_since_last_change >= decision_interval:
            # Choose action using trained model
            action = self._choose_action(state)
            
            # --- DEBUG: Print Decision Info ---
            if self.model is not None:
                # Summarize state (count occupied cells per lane group)
                lane_occupancy = []
                for g in range(8):
                    count = sum(state[g*10 : (g+1)*10])
                    if count > 0:
                        lane_name = ["W", "WL", "N", "NL", "E", "EL", "S", "SL"][g]
                        lane_occupancy.append(f"{lane_name}:{int(count)}")
                
                state_str = ", ".join(lane_occupancy) if lane_occupancy else "Empty Intersection"
                print(f"[{self.tls_id}] State: {{{state_str}}} -> Action: {int(action)} (Phase {int(action)})")
            
            # Apply action (with yellow phase transition if needed)
            if action != self.current_phase:
                self._set_yellow_phase(self.current_phase)
                self.current_phase = action
                self.metrics['phase_changes'] += 1
                print(f"   ⚠️ Switching: Initiating Yellow Phase -> Target: {int(action)}")
            
            # --- VERIFICATION: Check if SUMO received the signal ---
            try:
                actual_phase = traci.trafficlight.getPhase(self.tls_id)
                # Note: Might be yellow phase now, or green if no yellow needed
                print(f"   ✅ SUMO Confirmed: Traffic Light is now at Phase {actual_phase}")
            except:
                print("   ❌ SUMO Verification Failed")
                
            self.time_since_last_change = 0
            
            # Record decision
            self.metrics['decisions'].append({
                'step': simulation_step,
                'state': state.tolist(),
                'action': int(action),
                'waiting_time': self.total_waiting_time,
                'queue_length': self.queue_length
            })
        else:
            # Continue current phase
            if self.time_since_last_change == self.yellow_duration:
                # Yellow phase complete, activate green
                self._set_green_phase(self.current_phase)
                print(f"   🟢 Green Activated: Phase {self.current_phase}")
        
        self.time_since_last_change += 1
        
        # Update metrics
        self.metrics['waiting_time'].append(self.total_waiting_time)
        self.metrics['queue_length'].append(self.queue_length)
    
    def _choose_action(self, state: np.ndarray) -> int:
        """
        Choose action using trained RL model.
        
        Args:
            state: Current traffic state (80-dimensional vector)
            
        Returns:
            Action index (0-3)
        """
        if self.model is not None:
            try:
                q_values = self.model.predict_one(state)
                formatted_q = [f"{q:.2f}" for q in q_values]
                # print(f"[{self.tls_id}] Q-Values: {formatted_q}") # Uncomment for full Q-value logs
                action = np.argmax(q_values)
                return action
            except Exception as e:
                print(f"⚠️ Model prediction failed: {e}")
        
        # Fallback: simple round-robin
        return (self.current_phase + 1) % self.num_actions
    
    def _get_state(self) -> np.ndarray:
        """
        Get current traffic state from SUMO.
        State is 80-dimensional vector representing cell occupancy.
        
        Structure: 8 Lane Groups × 10 Distance Cells = 80 Inputs
        Values: 1 if car present in cell, 0 if empty
        
        Returns:
            80-dimensional numpy array
        """
        state = np.zeros(self.num_states, dtype=np.float32)
        
        try:
            # Dynamically get controlled lanes for this TLS
            controlled_lanes = traci.trafficlight.getControlledLanes(self.tls_id)
            # Remove duplicates (getControlledLanes returns a list with duplicates for multiple connections)
            incoming_lanes = list(set(controlled_lanes))
            
            for lane_id in incoming_lanes:
                lane_group = self._get_lane_group(lane_id)
                if lane_group == -1: 
                    continue

                # Get vehicles on this lane
                vehicles = traci.lane.getLastStepVehicleIDs(lane_id)
                
                for car_id in vehicles:
                    lane_pos = traci.vehicle.getLanePosition(car_id)
                    lane_len = traci.lane.getLength(lane_id)
                    
                    # Invert position (0 = at traffic light, lane_len = far away)
                    dist_to_tls = lane_len - lane_pos
                    
                    # Map distance to cell (0-9)
                    if dist_to_tls < 7: 
                        lane_cell = 0
                    elif dist_to_tls < 14: 
                        lane_cell = 1
                    elif dist_to_tls < 21: 
                        lane_cell = 2
                    elif dist_to_tls < 28: 
                        lane_cell = 3
                    elif dist_to_tls < 40: 
                        lane_cell = 4
                    elif dist_to_tls < 60: 
                        lane_cell = 5
                    elif dist_to_tls < 100: 
                        lane_cell = 6
                    elif dist_to_tls < 160: 
                        lane_cell = 7
                    elif dist_to_tls < 400: 
                        lane_cell = 8
                    else: 
                        lane_cell = 9
                    
                    # Compose position index (0-79)
                    # Index = lane_group * 10 + lane_cell
                    car_position = lane_group * 10 + lane_cell
                    
                    if 0 <= car_position < self.num_states:
                        state[car_position] = 1.0
                    
        except traci.exceptions.TraCIException as e:
            print(f"⚠️ TraCI error in _get_state: {e}")
        except Exception as e:
            print(f"⚠️ Error in _get_state: {e}")
        
        return state
    
    def _get_lane_group(self, lane_id: str) -> int:
        """
        Map lane ID to lane group index (0-7) based on compass direction and turn type.
        
        Lane Groups:
        0: W (West Inbound Straight/Right)
        1: WL (West Left-Turn)
        2: N (North Inbound Straight/Right)
        3: NL (North Left-Turn)
        4: E (East Inbound Straight/Right)
        5: EL (East Left-Turn)
        6: S (South Inbound Straight/Right)
        7: SL (South Left-Turn)
        
        Args:
            lane_id: SUMO lane ID
            
        Returns:
            Lane group index (0-7), or -1 if cannot be determined
        """
        try:
            shape = traci.lane.getShape(lane_id)
            if len(shape) < 2: 
                return -1
            
            # Vector from start to end of lane
            x1, y1 = shape[-2]
            x2, y2 = shape[-1]
            dx = x2 - x1
            dy = y2 - y1
            
            # Determine main direction based on angle
            # 0° is East, 90° is North, 180° is West, 270° is South
            angle = np.degrees(np.arctan2(dy, dx)) % 360
            
            # Map angle to base direction (even indices: straight/right)
            # The lane is coming FROM the opposite direction TO the traffic light
            base_direction = -1
            
            if 315 <= angle or angle < 45:  # East incoming (from West)
                base_direction = 0  # W group
            elif 45 <= angle < 135:  # North incoming (from South)
                base_direction = 6  # S group
            elif 135 <= angle < 225:  # West incoming (from East)
                base_direction = 4  # E group
            elif 225 <= angle < 315:  # South incoming (from North)
                base_direction = 2  # N group
                
            if base_direction == -1: 
                return -1
            
            # Check if this is a left turn lane
            # Heuristic: Check lane connections or use lane index
            is_left = self._is_left_turn_lane(lane_id)
            
            # Add 1 to base direction if it's a left turn lane
            return base_direction + (1 if is_left else 0)
            
        except Exception as e:
            print(f"⚠️ Error determining lane group for {lane_id}: {e}")
            return -1
    
    def _is_left_turn_lane(self, lane_id: str) -> bool:
        """
        Determine if a lane is a left turn lane.
        
        Args:
            lane_id: SUMO lane ID
            
        Returns:
            True if left turn lane, False otherwise
        """
        try:
            # Method 1: Check lane connections
            links = traci.lane.getLinks(lane_id)
            for link in links:
                # Link format: (toLane, viaLane, direction, ...)
                if len(link) >= 3:
                    direction = link[2]
                    if direction in ['l', 'L']:  # Left turn
                        return True
            
            # Method 2: Check if it's the leftmost lane (in countries with right-hand traffic)
            edge_id = traci.lane.getEdgeID(lane_id)
            num_lanes = traci.edge.getLaneNumber(edge_id)
            
            if num_lanes > 1:
                # Extract lane index from lane_id (format: edge_id_index)
                lane_index = int(lane_id.split('_')[-1])
                # In SUMO, higher index = leftmost lane (for right-hand traffic)
                if lane_index == num_lanes - 1:
                    return True
            
            return False
            
        except Exception as e:
            return False
    
    def _collect_waiting_times(self):
        """
        Collect waiting times for all vehicles in incoming lanes.
        Updates total_waiting_time.
        """
        try:
            controlled_lanes = traci.trafficlight.getControlledLanes(self.tls_id)
            incoming_lanes = list(set(controlled_lanes))
            
            current_waiting_time = 0
            
            for lane in incoming_lanes:
                vehicles = traci.lane.getLastStepVehicleIDs(lane)
                for car_id in vehicles:
                    wait_time = traci.vehicle.getAccumulatedWaitingTime(car_id)
                    current_waiting_time += wait_time
            
            self.total_waiting_time = current_waiting_time
            
        except traci.exceptions.TraCIException:
            pass
    
    def _get_queue_length(self) -> int:
        """
        Get total number of halted vehicles in incoming lanes.
        
        Returns:
            Queue length (number of vehicles)
        """
        queue_length = 0
        
        try:
            controlled_lanes = traci.trafficlight.getControlledLanes(self.tls_id)
            incoming_lanes = list(set(controlled_lanes))
            
            for lane in incoming_lanes:
                queue_length += traci.lane.getLastStepHaltingNumber(lane)
        except traci.exceptions.TraCIException:
            pass
        
        return queue_length
    
    def _set_yellow_phase(self, old_action: int):
        """
        Activate yellow phase for transition.
        
        Args:
            old_action: Previous action/phase index
        """
        yellow_phase_code = old_action * 2 + 1
        
        try:
            # Check if phase exists
            max_phase = 0
            logics = traci.trafficlight.getAllProgramLogics(self.tls_id)
            if logics:
                max_phase = len(logics[0].phases) - 1
            
            if yellow_phase_code <= max_phase:
                traci.trafficlight.setPhase(self.tls_id, yellow_phase_code)
        except traci.exceptions.TraCIException:
            pass
    
    def _set_green_phase(self, action: int):
        """
        Activate green phase.
        
        Args:
            action: Action index (0-3)
        """
        phase_map = {
            0: self.PHASE_NS_GREEN,
            1: self.PHASE_NSL_GREEN,
            2: self.PHASE_EW_GREEN,
            3: self.PHASE_EWL_GREEN
        }
        
        target_phase = phase_map.get(action, 0)
        
        try:
            # Check if phase exists
            max_phase = 0
            logics = traci.trafficlight.getAllProgramLogics(self.tls_id)
            if logics:
                max_phase = len(logics[0].phases) - 1
                
            if target_phase <= max_phase:
                traci.trafficlight.setPhase(self.tls_id, target_phase)
            else:
                # Fallback: use modulo to wrap around
                traci.trafficlight.setPhase(self.tls_id, target_phase % (max_phase + 1))
                 
        except traci.exceptions.TraCIException:
            pass
    
    def get_metrics(self) -> Dict:
        """
        Get performance metrics (called by dual_simulation_manager).
        
        Returns:
            Dictionary with all metrics
        """
        return {
            'tls_id': self.tls_id,
            'type': 'rl_based_dqn',
            'avg_waiting_time': np.mean(self.metrics['waiting_time']) if self.metrics['waiting_time'] else 0,
            'avg_queue_length': np.mean(self.metrics['queue_length']) if self.metrics['queue_length'] else 0,
            'total_phase_changes': self.metrics['phase_changes'],
            'current_phase': self.current_phase,
            'total_switches': self.metrics['phase_changes']  # For compatibility
        }
    
    def reset(self):
        """Reset agent state for new episode."""
        self.current_phase = 0
        self.time_since_last_change = 0
        self.waiting_times = {}
        self.total_waiting_time = 0
        self.queue_length = 0
        self.metrics = {
            'waiting_time': [],
            'queue_length': [],
            'throughput': 0,
            'phase_changes': 0,
            'decisions': []
        }
