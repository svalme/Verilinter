// breadth: reports | One variable written by two always_comb blocks.
module top(input logic a, b, output logic y);
  always_comb y = a;
  always_comb y = b;
endmodule

// breadth: clean | Variables with the same name declared inside two different blocks are two variables.
// pair: shared-versus-block-local
module top(input logic [3:0] a, b, output logic [3:0] o1, o2);
  always_comb begin : blk_a
    automatic int unsigned shift;
    shift = a;
    o1 = shift[3:0];
  end
  always_comb begin : blk_b
    automatic int unsigned shift;
    shift = b;
    o2 = shift[3:0];
  end
endmodule

// breadth: reports | The same name written from two blocks when it is declared once, outside them.
// pair: shared-versus-block-local
module top(input logic [3:0] a, b, output logic [3:0] o1, o2);
  int unsigned shift;
  always_comb begin : blk_a
    shift = a;
    o1 = shift[3:0];
  end
  always_comb begin : blk_b
    shift = b;
    o2 = shift[3:0];
  end
endmodule

// breadth: clean | An initial block and a final block each declare their own file handle.
module top;
  initial begin
    int fh;
    fh = 1;
  end
  final begin
    int fh;
    fh = 2;
  end
endmodule

// breadth: clean | Different bits of one vector written by different blocks.
module top(input logic a, b, output logic [1:0] y);
  always_comb y[0] = a;
  always_comb y[1] = b;
endmodule

// breadth: reports | A variable written by a continuous assignment and declared as an output of a clocking block is reported: the declaration is enough, no synchronous drive is needed.
// pair: clocking-output-continuous-vs-procedural
module top(input clk, input in);
  logic sig;
  assign sig = in;
  clocking cb @(posedge clk);
    output sig;
  endclocking
endmodule

// breadth: clean | A variable written by a procedural block beside a clocking block output is not reported; the writes happen in an arbitrary order and the last one wins.
// pair: clocking-output-continuous-vs-procedural
module top(input clk, input in);
  logic sig;
  always @(posedge clk) sig <= in;
  clocking cb @(posedge clk);
    output sig;
  endclocking
endmodule

// breadth: clean | One variable that is an output of two clocking blocks on different edges is not reported; the last drive wins.
module top(input clk);
  logic sig;
  clocking pe @(posedge clk);
    output sig;
  endclocking
  clocking ne @(negedge clk);
    output sig;
  endclocking
endmodule

// breadth: clean | A net written by a continuous assignment beside a clocking block output is not reported; the drivers of a net are resolved.
module top(input clk, input in);
  wire sig;
  assign sig = in;
  clocking cb @(posedge clk);
    output sig;
  endclocking
endmodule

// breadth: clean | A clocking block that only reads a signal does not drive it, so a continuous assignment to it is not reported.
module top(input clk, input in);
  logic sig;
  assign sig = in;
  clocking cb @(posedge clk);
    input sig;
  endclocking
endmodule

// breadth: gap | A variable written by a primitive output and declared as an output of a clocking block is a conflict that is not detected, because a primitive output is not recorded as a driver.
module top(input clk, input in);
  logic sig;
  buf (sig, in);
  clocking cb @(posedge clk);
    output sig;
  endclocking
endmodule

// breadth: reports | A variable written inside a task body and by a continuous assignment is reported: a variable cannot be written both continuously and procedurally, whichever process calls the task.
// pair: task-write-continuous-vs-procedural
module top(input clk, input d, output logic v);
  task automatic set_v(input logic x);
    v = x;
  endtask
  always @(posedge clk) set_v(d);
  assign v = d;
endmodule

// breadth: clean | A variable written inside a task body and by the process that calls the task is not reported: the task's writes are that process's writes.
// pair: task-write-continuous-vs-procedural
module top(input sel, input d, output logic v);
  task automatic set_v(input logic x);
    v = x;
  endtask
  always_comb begin
    v = 1'b0;
    if (sel) set_v(d);
  end
endmodule

// breadth: clean | A variable written inside a task body that one process calls, and written directly by a clocked block, is not reported: both are procedural writes.
module top(input clk, input d, output logic v);
  task automatic set_v(input logic x);
    v = x;
  endtask
  always @(posedge clk) set_v(d);
  always @(negedge clk) v <= d;
endmodule

// breadth: gap | A variable written inside a task body called from one process and written directly by another process is not reported as written from two processes, because the writes of a task body are not attributed to the processes that call it.
module top(input sel, input sel2, input d, output logic v);
  task automatic set_v(input logic x);
    v = x;
  endtask
  always_comb begin
    if (sel) set_v(d);
  end
  always_comb begin
    if (sel2) v = 1'b1;
  end
endmodule

// breadth: reports | A variable written by two plain always blocks with different sensitivity lists is reported: the lists do not make the writes exclusive.
// pair: plain-always-whole-variable-vs-disjoint-bits
module top(input a, input b, output logic y);
  always @(a) y = 1'b1;
  always @(b) y = 1'b0;
endmodule

// breadth: clean | The same two plain always blocks writing different bits of one vector are not reported.
// pair: plain-always-whole-variable-vs-disjoint-bits
module top(input a, input b, output logic [1:0] y);
  always @(a) y[0] = 1'b1;
  always @(b) y[1] = 1'b0;
endmodule
