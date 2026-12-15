// breadth: reports | A shorthand `.name` connection joins a signal of another width to the port, and the language requires equivalent types there.
// pair: shorthand-width
module child(input [3:0] a);
endmodule
module top;
  wire [7:0] a;
  child u1(.a);
endmodule

// breadth: clean | The same shorthand connection with a signal of the port's width.
// pair: shorthand-width
module child(input [3:0] a);
endmodule
module top;
  wire [3:0] a;
  child u1(.a);
endmodule

// breadth: reports | A `.*` connection joins a signal of another width to the port.
// pair: wildcard-width
module child(input [3:0] a);
endmodule
module top;
  wire [7:0] a;
  child u1(.*);
endmodule

// breadth: clean | The same `.*` connection with a signal of the port's width.
// pair: wildcard-width
module child(input [3:0] a);
endmodule
module top;
  wire [3:0] a;
  child u1(.*);
endmodule

// breadth: reports | A shorthand connection of an unsigned net to a signed port.
// pair: shorthand-sign
module child(input logic signed [3:0] p);
endmodule
module top(input logic [3:0] p, output logic o);
  child u(.p);
  assign o = 1'b0;
endmodule

// breadth: clean | The same shorthand connection of a signed signal to a signed port.
// pair: shorthand-sign
module child(input logic signed [3:0] p);
endmodule
module top(input logic signed [3:0] p, output logic o);
  child u(.p);
  assign o = 1'b0;
endmodule

// breadth: reports | A wildcard connection pairs an unsigned net with a signed port of the same name.
// pair: wildcard-sign
module child(input logic signed [3:0] p);
endmodule
module top(input logic [3:0] p, output logic o);
  child u(.*);
  assign o = 1'b0;
endmodule

// breadth: clean | The same wildcard connection of a signed signal to a signed port.
// pair: wildcard-sign
module child(input logic signed [3:0] p);
endmodule
module top(input logic signed [3:0] p, output logic o);
  child u(.*);
  assign o = 1'b0;
endmodule

// breadth: reports | A 2-state signal joined to a 4-state port is not an equivalent type even at the same width and sign.
// pair: shorthand-state
module child(input logic [3:0] a);
endmodule
module top;
  bit [3:0] a;
  child u1(.a);
endmodule

// breadth: clean | A 4-state signal joined to a 4-state port.
// pair: shorthand-state
module child(input logic [3:0] a);
endmodule
module top;
  logic [3:0] a;
  child u1(.a);
endmodule

// breadth: reports | The 2-state and 4-state difference is judged for `.*` too.
// pair: wildcard-state
module child(input logic [3:0] a);
endmodule
module top;
  bit [3:0] a;
  child u1(.*);
endmodule

// breadth: clean | A net and a variable are both 4-state, so a net port takes a `logic` signal.
// pair: wildcard-state
module child(input wire [3:0] a);
endmodule
module top;
  logic [3:0] a;
  child u1(.*);
endmodule

// breadth: reports | An output port is joined to the signal the same way, so a narrower signal on an output is reported too.
// pair: output-width
module child(output [7:0] a);
  assign a = 8'd1;
endmodule
module top;
  wire [3:0] a;
  child u1(.a);
endmodule

// breadth: clean | An output port joined to a signal of its own width.
// pair: output-width
module child(output [7:0] a);
  assign a = 8'd1;
endmodule
module top;
  wire [7:0] a;
  child u1(.a);
endmodule

// breadth: reports | An inout port is joined by the same requirement, whatever the direction.
// pair: inout-width
module child(inout [7:0] a);
endmodule
module top;
  wire [3:0] a;
  child u1(.a);
endmodule

// breadth: clean | An inout port joined to a signal of its own width.
// pair: inout-width
module child(inout [7:0] a);
endmodule
module top;
  wire [7:0] a;
  child u1(.a);
endmodule

// breadth: reports | The width is judged in each instance: this instance's port is wider than the signal.
// pair: parameter-width
module child #(parameter int W = 4) (input [W-1:0] a);
endmodule
module top;
  wire [3:0] a;
  child #(.W(8)) u1(.a);
endmodule

// breadth: clean | The same connection with the override that makes the port the signal's width.
// pair: parameter-width
module child #(parameter int W = 4) (input [W-1:0] a);
endmodule
module top;
  wire [3:0] a;
  child #(.W(4)) u1(.a);
endmodule

// breadth: clean | An explicit connection is an assignment the language accepts at any width, so the risk rule owns it.
module child(input [3:0] a);
endmodule
module top;
  wire [7:0] a;
  child u1(.a(a));
endmodule

// breadth: clean | A port the `.*` does not find a signal for takes its default value and joins nothing.
module child(input [3:0] a = 4'd1);
endmodule
module top;
  child u1(.*);
endmodule

// breadth: clean | An instance array shares the signal among its elements or gives each a slice, and the language accepts both.
module child(input [3:0] a);
endmodule
module top;
  wire [7:0] a;
  child u1 [1:0] (.a);
endmodule

// breadth: gap | An enumeration type is not equivalent to a plain vector of the same width, sign and state, but the rule compares only the bits, sign and state.
module child(input logic [1:0] a);
endmodule
module top;
  typedef enum logic [1:0] {X, Y} e_t;
  e_t a;
  child u1(.a);
endmodule
