// breadth: reports | An unsigned difference goes below zero when the second operand is larger (3 - 5 gives 14 in 4 bits).
// pair: borrow-unsigned
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a - b;
endmodule

// breadth: clean | A sum cannot go below zero: this rule reads differences only (the carry rule reads the sum).
// pair: borrow-unsigned
module top(input wire [3:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = a + b;
endmodule

// breadth: reports | A wider target does not help an unsigned difference: 3 - 5 is still a large value in 5 bits.
// pair: borrow-target-width
module top(input wire [3:0] a, input wire [3:0] b, output wire [4:0] o);
  assign o = a - b;
endmodule

// breadth: clean | A target narrower than the operands is truncation, which `ARITHMETIC_RESULT_TRUNCATION` owns.
// pair: borrow-target-width
module top(input wire [7:0] a, input wire [7:0] b, output wire [3:0] o);
  assign o = a - b;
endmodule

// breadth: reports | A counter decrement goes below zero at its bottom value.
// pair: borrow-counter
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c <= c - 1;
endmodule

// breadth: clean | A difference of two constants has one value that is not negative (a parameter arithmetic idiom): it cannot go below zero.
// pair: borrow-counter
module top #(parameter N = 8)(output wire [3:0] o);
  assign o = N - 1;
endmodule

// breadth: reports | A compound `-=` is the difference of the target and the right side.
// pair: borrow-compound
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c -= 1;
endmodule

// breadth: clean | A compound `+=` is a sum, which the carry rule reads and this rule does not.
// pair: borrow-compound
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c += 1;
endmodule

// breadth: reports | A variable plus a constant difference that is negative in the instance (`N - 1` with `N = 0`): the result can go below zero.
// pair: borrow-constant-value
module top #(parameter N = 0)(input wire [3:0] a, output wire [3:0] o);
  assign o = a + N - 1;
endmodule

// breadth: clean | The same expression where every term is a constant has one value and no variable that can wrap.
// pair: borrow-constant-value
module top #(parameter N = 3)(output wire [3:0] o);
  assign o = N + N - 1;
endmodule

// breadth: reports | A signed difference can leave the range of its target: -8 - 7 does not fit 4 signed bits.
// pair: borrow-signed
module top(input wire signed [3:0] a, input wire signed [3:0] b, output wire signed [3:0] o);
  assign o = a - b;
endmodule

// breadth: clean | A signed difference into a target one bit wider holds every difference.
// pair: borrow-signed
module top(input wire signed [3:0] a, input wire signed [3:0] b, output wire signed [4:0] o);
  assign o = a - b;
endmodule

// breadth: clean | A signed chain that adds is owned by the carry rule, so this rule does not report it a second time.
// pair: borrow-signed-owner
module top(input wire signed [3:0] a, input wire signed [3:0] b, input wire signed [3:0] c, output wire signed [3:0] o);
  assign o = a + b - c;
endmodule

// breadth: reports | A signed chain that only subtracts is owned by this rule.
// pair: borrow-signed-owner
module top(input wire signed [3:0] a, input wire signed [3:0] b, input wire signed [3:0] c, output wire signed [3:0] o);
  assign o = a - b - c;
endmodule
