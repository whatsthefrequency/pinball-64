; Zero page shared by the interrupt (irq.s, game.s, physics.s) and the main program.
irq_tmp:   .res 2
frames:    .res 2               ; 50 Hz counter
flip_req:  .res 1               ; 1 = apply the n_ values at the next bottom border
bank:      .res 1               ; cartridge bank the main program uses: the interrupt puts it back
v_i:       .res 1               ; the picture on screen: place of the camera along the table and to the side. $ff = none yet
v_j:       .res 1
n_i:       .res 1               ; the one being drawn
n_j:       .res 1
v_scr:     .res 1               ; $d018 screen bits, $00 or $10
n_scr:     .res 1
v_part:    .res 1               ; which part of the table, and bank of the VIC, that is: 0, 1, 2
n_part:    .res 1
d018:      .res 4               ; per band
src_base:  .res 1               ; where the drawing code reads and writes now
dst_base:  .res 1

; The ball. Places: 256 = one unit. Speeds: 4096 = one unit a step, 4 steps in a frame (or 2 twice as long, see stride)
bx:        .res 2
by:        .res 2
vx:        .res 2
vy:        .res 2
dx:        .res 2               ; speed / 16
dy:        .res 2
moved:     .res 1               ; 0 = dx and dy have to be worked out again
gate:      .res 1               ; 1 = the ball has left the starting lane
lost:      .res 1               ; 1 = it is in the lava
tick:      .res 1
pose:      .res 2               ; left and right flipper: position, 0..POSES-1
going:     .res 2               ; 1 = moving up in this step
button:    .res 2
steps:     .res 1

; A surface it touches
near:      .res 1
face:      .res 1
kind:      .res 1
nxs:       .res 1               ; sign of the direction's x and y
nys:       .res 1
nxa:       .res 1               ; and size
nya:       .res 1
bnc:       .res 1
kck:       .res 2
frm:       .res 2
surf:      .res 2               ; speed of the surface
flipd:     .res 1               ; $ff = seen in the mirror
speed:     .res 2
push:      .res 2
side:      .res 1
flip_row:  .res 1
pair:      .res 1
map:       .res 2
p0:        .res 1               ; products
p1:        .res 1
p2:        .res 1
sq1l:      .res 2               ; pointers into the tables of squares
sq1h:      .res 2
sq2l:      .res 2
sq2h:      .res 2
hit:       .res 1               ; what was hit in this frame: 1 + kind, 0 = nothing
hard:      .res 1               ; how hard
hit_x:     .res 1               ; and where the ball was
hit_y:     .res 1

; The game
joy:       .res 1
state:     .res 1               ; PLAY, WAIT, EATEN, OVER
timer:     .res 1
charge:    .res 1               ; of the plunger
cam_i:     .res 2               ; the camera: place along and aside, 1/256 first
cam_j:     .res 2
w_i:       .res 1               ; the picture it should be
w_j:       .res 1
goal:      .res 2
ball_no:   .res 1
score:     .res 3               ; BCD
started:   .res 1
ball_on:   .res 1               ; the ball's bits of $d015 and $d010
ball_hi:   .res 1
flip_hi:   .res 2               ; bits of $d010 of the upper and the lower flippers
low_on:    .res 1               ; 1 = the lower ones can be seen: the sprites are used again further down. $80 = the title, and its credit in the border
shape:     .res 1               ; wanted: number of the picture's third, and position
shown:     .res 1
ptr:       .res 2
loading:   .res 1               ; the slot that the main program fills now
shake:     .res 1               ; frames left of a nudge
jolt:      .res 1               ; pixels it moves the picture now
tilt:      .res 1               ; rises with every nudge, and sinks slowly
tilted:    .res 1               ; 1 = Jotun is awake
goal_ptr:  .res 2
fire_old:  .res 1               ; fire and down as they were
fire_new:  .res 1               ; ... and which of them were pressed just now
sx:        .res 2
size:      .res 1
drop:      .res 1
glow:      .res 1               ; 1 = several balls, and they are drawn that way (multi.s)
stride:    .res 1               ; 1 = two long steps in a frame instead of four
