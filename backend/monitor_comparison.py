"""
Real-time comparison dashboard for Fixed vs RL traffic control
Shows live metrics and highlights key differences
"""

import requests
import time
import os
from colorama import init, Fore, Back, Style

init(autoreset=True)

API_URL = "http://localhost:8000/api/simulation/status"

def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def print_header():
    print(Fore.CYAN + "=" * 80)
    print(Fore.CYAN + "  🚦 TRAFFIC CONTROL COMPARISON: FIXED vs RL 🚦")
    print(Fore.CYAN + "=" * 80)
    print()

def print_metrics_comparison(data):
    """Display side-by-side comparison"""
    
    fixed = data.get('fixed', {})
    rl = data.get('rl', {})
    
    # Header
    print(f"{'METRIC':<30} {'FIXED (30s)':<20} {'RL (Adaptive)':<25} {'DIFFERENCE':<15}")
    print("-" * 90)
    
    # Average Wait Time
    fixed_wait = fixed.get('avg_wait_time', 0)
    rl_wait = rl.get('avg_wait_time', 0)
    diff_wait = fixed_wait - rl_wait
    color_wait = Fore.GREEN if diff_wait > 0 else Fore.RED
    print(f"{'Avg Wait Time (s)':<30} {fixed_wait:<20.2f} {rl_wait:<25.2f} {color_wait}{diff_wait:+.2f}{Style.RESET_ALL}")
    
    # Throughput
    fixed_arrived = fixed.get('total_arrived', 0)
    rl_arrived = rl.get('total_arrived', 0)
    diff_arrived = rl_arrived - fixed_arrived
    color_arrived = Fore.GREEN if diff_arrived > 0 else Fore.RED
    print(f"{'Vehicles Completed':<30} {fixed_arrived:<20} {rl_arrived:<25} {color_arrived}{diff_arrived:+d}{Style.RESET_ALL}")
    
    # Active Vehicles
    fixed_active = fixed.get('active_vehicles', 0)
    rl_active = rl.get('active_vehicles', 0)
    diff_active = fixed_active - rl_active
    color_active = Fore.GREEN if diff_active > 0 else Fore.RED
    print(f"{'Active Vehicles':<30} {fixed_active:<20} {rl_active:<25} {color_active}{diff_active:+d}{Style.RESET_ALL}")
    
    # Phase Switches
    fixed_switches = fixed.get('total_switches', 0)
    rl_switches = rl.get('total_switches', 0)
    print(f"{'Phase Switches':<30} {fixed_switches:<20} {rl_switches:<25} {'(adaptive)'}")
    
    print()
    print("=" * 90)
    print(Fore.YELLOW + "  RL ADAPTIVE FEATURES (What Makes It Smart!)")
    print(Fore.YELLOW + "=" * 90)
    print()
    
    # RL-specific metrics
    phase_changes = rl.get('phase_changes', 0)
    print(f"  💡 Model-Based Decisions: {phase_changes}")
    
    print()
    
    # Overall improvement
    improvement = data.get('improvement_percentage', 0)
    if improvement > 0:
        print(Fore.GREEN + f"✅ OVERALL IMPROVEMENT: {improvement:.1f}% reduction in wait time!")
    elif improvement < 0:
        print(Fore.RED + f"⚠️  Currently: {abs(improvement):.1f}% longer wait (early simulation)")
    
    print()
    print(f"Simulation Time: {data.get('time', 0):.1f}s")

def monitor_simulation():
    """Continuously monitor and display simulation stats"""
    
    print_header()
    print(Fore.YELLOW + "Connecting to simulation...")
    print()
    
    iteration = 0
    
    try:
        while True:
            try:
                response = requests.get(API_URL, timeout=2)
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Check if simulation is running
                    if data.get('status') == 'running':
                        comparison = data.get('comparison', {})
                        
                        if iteration % 10 == 0:  # Update display every 10 iterations
                            clear_screen()
                            print_header()
                            print_metrics_comparison(comparison)
                            print(Fore.CYAN + "Press Ctrl+C to exit | Updating every 1 second...")
                        
                        iteration += 1
                    else:
                        print(Fore.YELLOW + f"Simulation status: {data.get('status', 'unknown')}")
                        print("Waiting for simulation to start...")
                
                else:
                    print(Fore.RED + f"Error: API returned status {response.status_code}")
                    
            except requests.exceptions.ConnectionError:
                print(Fore.RED + "Could not connect to backend. Is it running?")
                print(f"Make sure server is running at {API_URL}")
                break
            except requests.exceptions.Timeout:
                print(Fore.YELLOW + "Request timeout, retrying...")
            
            time.sleep(1)
            
    except KeyboardInterrupt:
        print()
        print(Fore.CYAN + "Monitoring stopped.")
        print()

if __name__ == "__main__":
    monitor_simulation()
