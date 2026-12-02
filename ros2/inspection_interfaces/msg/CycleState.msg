# Session-scoped synthetic part identity and exact image correlation header.
string cycle_id
std_msgs/Header source_header
uint8 WAITING=0
uint8 RELEASED=1
uint8 REVIEW_BUFFER=2
uint8 REJECT_BUFFER=3
uint8 SAFETY_HOLD=4
uint8 state
string reason
# Cumulative simulated destinations, not physical actuator feedback.
uint32 released_count
uint32 review_count
uint32 rejected_count
uint32 safety_hold_count
