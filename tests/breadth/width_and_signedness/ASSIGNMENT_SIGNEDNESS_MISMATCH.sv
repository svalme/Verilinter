// breadth: reports | Assigning an unsigned expression to a signed target without explicit cast is reported.
// pair: unsigned-to-signed
module top(input logic [3:0] u, output logic signed [3:0] s);
  assign s = u;
endmodule

// breadth: clean | Assigning a signed expression to a signed target is not reported.
// pair: unsigned-to-signed
module top(input logic signed [3:0] a, output logic signed [3:0] s);
  assign s = a;
endmodule

// breadth: reports | Assigning a signed expression to an unsigned target without explicit cast is reported.
// pair: signed-to-unsigned
module top(input logic signed [3:0] s, output logic [3:0] u);
  assign u = s;
endmodule

// breadth: clean | Assigning an unsigned expression to an unsigned target is not reported.
// pair: signed-to-unsigned
module top(input logic [3:0] a, output logic [3:0] u);
  assign u = a;
endmodule

// breadth: clean | An explicit signed cast on an unsigned expression satisfies signedness matching.
module top(input logic [3:0] u, output logic signed [3:0] s);
  assign s = signed'(u);
endmodule

// breadth: clean | An explicit unsigned cast on a signed expression satisfies signedness matching.
module top(input logic signed [3:0] s, output logic [3:0] u);
  assign u = unsigned'(s);
endmodule

// breadth: clean | Procedural nonblocking assignment with matching signed types is not reported.
// pair: procedural-signedness
module top(input logic clk, input logic signed [3:0] i, output logic signed [3:0] o);
  always_ff @(posedge clk) begin
    o <= i;
  end
endmodule

// breadth: reports | Procedural nonblocking assignment of an unsigned value to a signed target is reported.
// pair: procedural-signedness
module top(input logic clk, input logic [3:0] u, output logic signed [3:0] s);
  always_ff @(posedge clk) begin
    s <= u;
  end
endmodule

// breadth: reports | A blocking procedural assignment of an unsigned value to a signed target is reported.
module top(input logic [3:0] u, output logic signed [3:0] s);
  always_comb s = u;
endmodule

// breadth: reports | A sized unsigned literal assigned to a signed target is reported.
module top(output logic signed [3:0] s);
  assign s = 4'd5;
endmodule

// breadth: clean | A signed sized literal whose value is not negative reads the same in an unsigned target.
module top(output logic [3:0] u);
  assign u = 4'sd5;
endmodule

// breadth: reports | A mismatch is reported when the target is wider than the source.
module top(input logic [3:0] u, output logic signed [7:0] s);
  assign s = u;
endmodule

// breadth: reports | A conditional expression with one unsigned arm assigned to a signed target is reported.
module top(input logic c, input logic [3:0] u, input logic signed [3:0] a, output logic signed [3:0] s);
  assign s = c ? u : a;
endmodule

// breadth: reports | A signed integer assigned to an unsigned vector is reported.
module top(input integer n, output logic [31:0] u);
  assign u = n;
endmodule

// breadth: reports | A declaration initializer with the wrong signedness is reported.
module top(input logic [3:0] u, output logic signed [3:0] o);
  logic signed [3:0] v = u;
  assign o = v;
endmodule

// breadth: clean | A $signed cast on an unsigned value satisfies signedness matching.
module top(input logic [3:0] u, output logic signed [3:0] s);
  assign s = $signed(u);
endmodule

// breadth: clean | An unsized decimal literal reads the same value signed or unsigned, so it is not compared for signedness.
module top(output logic [3:0] u);
  assign u = 5;
endmodule

// breadth: reports | A part-select is unsigned whatever its operand is, so a part-select assigned to a signed target is reported.
// pair: part-select-sign
module top(input logic [7:0] u, output logic signed [3:0] s);
  assign s = u[3:0];
endmodule

// breadth: reports | A sum of unsigned operands is unsigned (the type depends on the operands only), so it assigned to a signed target is reported.
// pair: arithmetic-sign
module top(input logic [3:0] u, output logic signed [3:0] s);
  assign s = u + 4'd1;
endmodule

// breadth: clean | A part-select assigned to an unsigned target is not reported.
// pair: part-select-sign
module top(input logic signed [7:0] a, output logic [3:0] u);
  assign u = a[3:0];
endmodule

// breadth: clean | A sum of two signed operands is signed, so it assigned to a signed target is not reported.
// pair: arithmetic-sign
module top(input logic signed [3:0] a, input logic signed [3:0] b, output logic signed [3:0] s);
  assign s = a + b;
endmodule

// breadth: reports | A sum of a signed and an unsigned operand is unsigned (any unsigned operand makes the result unsigned), so it is reported against a signed target.
// pair: mixed-operand-sign
module top(input logic signed [3:0] a, input logic [3:0] b, output logic signed [3:0] s);
  assign s = a + b;
endmodule

// breadth: clean | The same sum assigned to an unsigned target is not reported.
// pair: mixed-operand-sign
module top(input logic signed [3:0] a, input logic [3:0] b, output logic [3:0] u);
  assign u = a + b;
endmodule

// breadth: reports | A concatenation is unsigned whatever its operands are, so a concatenation of signed operands assigned to a signed target is reported.
// pair: concatenation-sign
module top(input logic signed [1:0] a, input logic signed [1:0] b, output logic signed [3:0] s);
  assign s = {a, b};
endmodule

// breadth: clean | A concatenation assigned to an unsigned target is not reported.
// pair: concatenation-sign
module top(input logic signed [1:0] a, input logic signed [1:0] b, output logic [3:0] u);
  assign u = {a, b};
endmodule

// breadth: reports | A comparison result is unsigned, so it assigned to a signed target is reported.
// pair: comparison-result-sign
module top(input logic [3:0] a, input logic [3:0] b, output logic signed [3:0] s);
  assign s = (a == b);
endmodule

// breadth: clean | A comparison result assigned to an unsigned target is not reported.
// pair: comparison-result-sign
module top(input logic [3:0] a, input logic [3:0] b, output logic [3:0] u);
  assign u = (a == b);
endmodule

// breadth: clean | A conditional whose arms are both non-negative decimal literals reads the same signed or unsigned, so assigning it to an unsigned target is not a mismatch (a decimal literal is signed, its value is the same).
// pair: non-negative-constant-expression
module top(input logic c, output logic [3:0] u);
  assign u = c ? 8 : 9;
endmodule

// breadth: reports | A conditional with a negative arm does not read the same in an unsigned target and is reported.
// pair: non-negative-constant-expression
module top(input logic c, output logic [3:0] u);
  assign u = c ? 8 : -1;
endmodule

// breadth: clean | A constant expression of decimal literals whose value is not negative reads the same in an unsigned target.
// pair: constant-expression-value
module top(output logic [31:0] u);
  assign u = 2**31 - 1;
endmodule

// breadth: reports | `~0` is the signed value -1, which sign-extends into an unsigned target wider than 32 bits, so the sign is not neutral.
// pair: constant-expression-value
module top(output logic [39:0] u);
  assign u = ~0;
endmodule

// breadth: clean | A localparam whose value is not negative is fixed (an instance cannot change it), so it reads the same in an unsigned target.
// pair: fixed-constant
module top(output logic [7:0] u);
  localparam integer BASE = 16;
  assign u = BASE;
endmodule

// breadth: clean | A signed `parameter integer` that every instance gives a value that is not negative reads the same in an unsigned target.
module top #(parameter integer BASE = 16)(output logic [7:0] u);
  assign u = BASE;
endmodule

// breadth: reports | A signed `parameter integer` that an instance overrides with a negative value does not read the same in an unsigned target, so it is reported in that instance.
// pair: fixed-constant
module child #(parameter integer BASE = 16)(output logic [7:0] u);
  assign u = BASE;
endmodule
module top(output logic [7:0] u);
  child #(.BASE(-1)) c (.u(u));
endmodule

// breadth: clean | The keyword cast `signed'(x)` states the signedness the author wants, as `$signed` does, so an unsigned operand assigned through it to a signed target is not a mismatch.
module top(input wire [3:0] a, output wire signed [3:0] o);
  assign o = signed'(a);
endmodule

// breadth: clean | The keyword cast `unsigned'(x)` states the signedness the author wants, so a signed operand assigned through it to an unsigned target is not a mismatch.
module top(input wire signed [3:0] s, output wire [3:0] o);
  assign o = unsigned'(s);
endmodule

// breadth: reports | The if branch holding the signed-to-unsigned assignment is the one the instance takes.
// pair: if-branch-reached
module leaf #(parameter bit EN = 1'b1)(input logic signed [7:0] s, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = s;
  end
endmodule
module top(input logic signed [7:0] s, output logic [7:0] y);
  leaf #(.EN(1'b1)) u (.s(s), .y(y));
endmodule

// breadth: clean | The if branch holding the signed-to-unsigned assignment is one the instance never takes.
// pair: if-branch-reached
module leaf #(parameter bit EN = 1'b0)(input logic signed [7:0] s, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = s;
  end
endmodule
module top(input logic signed [7:0] s, output logic [7:0] y);
  leaf #(.EN(1'b0)) u (.s(s), .y(y));
endmodule
