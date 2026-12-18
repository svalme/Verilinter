// breadth: reports | A plain signal narrower than its target is extended, which the rule reports.
// pair: plain-versus-left-shift
module top(input wire [3:0] a, output wire [7:0] o);
  assign o = a;
endmodule

// breadth: clean | A left shift into a wider target is sized on purpose to hold the result.
// pair: plain-versus-left-shift
module top(input wire [3:0] a, output wire [7:0] o);
  assign o = a << 2;
endmodule

// breadth: reports | A left shift whose operand is wider than the target loses bits.
module top(input wire [7:0] r, output wire [3:0] o);
  assign o = r << 1;
endmodule

// breadth: clean | A wide slice shifted left into a 32-bit target.
module top(input wire [31:0] r, output wire [31:0] o);
  assign o = r[31:12] << 12;
endmodule

// breadth: reports | A conditional expression narrower than the target is the same extension a plain signal gets.
module top(input wire s, input wire [3:0] a, b, output wire [7:0] o);
  assign o = s ? a : b;
endmodule

// breadth: clean | Whole unpacked arrays assigned from arrays of the same shape.
module top(output logic [31:0] o [10], output logic [31:0] o2 [10], input logic [31:0] i [10], input logic [31:0] st [2][10]);
  assign o = i;
  assign o2 = st[1];
endmodule

// breadth: reports | An array element wider than its target loses bits.
module top(output wire [7:0] x, input logic [15:0] one [4]);
  assign x = one[1];
endmodule

// breadth: reports | A function result narrower than the target is reported, with the width slang gives the call.
// pair: function-call-width
module top(input wire x, output wire [7:0] o);
  function automatic [3:0] f(input y);
    f = 4'h1;
  endfunction
  assign o = f(x);
endmodule

// breadth: clean | A function result of the target's width is not reported.
// pair: function-call-width
module top(input wire x, output wire [7:0] o);
  function automatic [7:0] f(input y);
    f = 8'h1;
  endfunction
  assign o = f(x);
endmodule

// breadth: reports | A cast to a width gives the expression that width, so a 4-bit cast assigned to an 8-bit target is reported.
// pair: cast-width
module top(input logic [7:0] b, output logic [7:0] o);
  assign o = 4'(b);
endmodule

// breadth: clean | A cast to the target's width is not reported.
// pair: cast-width
module top(input logic [3:0] b, output logic [7:0] o);
  assign o = 8'(b);
endmodule

// breadth: reports | An enum member of a 4-bit enum assigned to an 8-bit target is reported.
// pair: enum-member-width
module top(output logic [7:0] o);
  typedef enum logic [3:0] {E0, E1} e_t;
  assign o = E1;
endmodule

// breadth: clean | An enum member assigned to a target of the enum's base width is not reported.
// pair: enum-member-width
module top(output logic [3:0] o);
  typedef enum logic [3:0] {E0, E1} e_t;
  assign o = E1;
endmodule

// breadth: reports | A package constant narrower than the target is reported.
// pair: package-constant-width
package pk;
  localparam logic [3:0] NARROW = 4'd5;
endpackage
module top(output logic [7:0] o);
  assign o = pk::NARROW;
endmodule

// breadth: clean | A package constant assigned to a target of its declared width is not reported.
// pair: package-constant-width
package pk;
  localparam logic [3:0] NARROW = 4'd5;
endpackage
module top(output logic [3:0] o);
  assign o = pk::NARROW;
endmodule

// breadth: clean | A parameter with no type and no range takes its width from its value, which is no width the author declared, so it is not sized against the target.
// pair: untyped-parameter-declared-width
module top #(parameter LIMIT = 5)(output logic [7:0] o);
  assign o = LIMIT;
endmodule

// breadth: reports | The same parameter written with a range is sized by it.
// pair: untyped-parameter-declared-width
module top #(parameter [3:0] LIMIT = 5)(output logic [7:0] o);
  assign o = LIMIT;
endmodule

// breadth: reports | An element of a typedef'd unpacked array has the element's width, so a narrower value assigned to it is reported.
// pair: typedef-array-element-target
module top(input logic [7:0] n);
  typedef int unsigned list_t [2][3];
  list_t a;
  always_comb a[0][1] = n;
endmodule

// breadth: clean | An element of a typedef'd unpacked array assigned a value of the element's width is not reported; the target is not a single bit.
// pair: typedef-array-element-target
module top(input int unsigned n);
  typedef int unsigned list_t [2][3];
  list_t a;
  always_comb a[0][1] = n;
endmodule

// breadth: reports | An enum written with no base type has the base type `int`, so its 32-bit member assigned to an 8-bit target is reported.
// pair: default-enum-member-width
module top(output logic [7:0] o);
  typedef enum {D0, D1} d_t;
  assign o = D1;
endmodule

// breadth: clean | A member of an enum with no base type assigned to a 32-bit target is not reported.
// pair: default-enum-member-width
module top(output logic [31:0] o);
  typedef enum {D0, D1} d_t;
  assign o = D1;
endmodule

// breadth: reports | A compound `-=` with an operand wider than the target is the lossy direction of `o = o - a`.
// pair: compound-assignment-direction
module top(input logic clk, input logic [7:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o -= a;
endmodule

// breadth: clean | A compound `-=` with a narrower operand: the operand is extended inside the operation, so this rule reports no mismatch for it.
// pair: compound-assignment-direction
module top(input logic clk, input logic [1:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o -= a;
endmodule

// breadth: clean | A compound shift: the shift amount is self-determined, so its width does not meet the target's.
module top(input logic clk, input logic [7:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o >>= a;
endmodule

// breadth: reports | A conditional with an unsized literal arm hands over the other arm's bits when it is selected, so an 8-bit arm into a 4-bit target loses its upper bits whatever the literal arm is.
// pair: conditional-unsized-arm
module top(input wire c, input wire [7:0] d, output wire [3:0] o);
  assign o = c ? d : 0;
endmodule

// breadth: clean | The same conditional with an arm as wide as the target: the arm fits and the unsized literal takes the target's width.
// pair: conditional-unsized-arm
module top(input wire c, input wire [3:0] d, output wire [3:0] o);
  assign o = c ? d : 0;
endmodule

// breadth: reports | The unsized literal as the first arm does not change what the other arm loses.
module top(input wire c, input wire [7:0] d, output wire [3:0] o);
  assign o = c ? 0 : d;
endmodule

// breadth: reports | An unbased unsized fill literal (`'0`) has no width of its own either, so the wider arm is truncated.
module top(input wire c, input wire [7:0] d, output wire [3:0] o);
  assign o = c ? d : '0;
endmodule

// breadth: clean | A conditional with an unsized literal arm into a wider target: the literal takes the target's width and nothing is lost, so the narrower known arm is not a mismatch.
module top(input wire c, input wire [3:0] d, output wire [7:0] o);
  assign o = c ? d : 0;
endmodule

// breadth: reports | A wider net assigned to a narrower register inside a generate loop body is reported.
// pair: generate-loop-body-width
module top(output reg [3:0] rw);
  wire [4:0] w = 5'd1;
  for (genvar g = 0; g < 1; ++g) begin : gen_assign
    initial rw = w;
  end
endmodule

// breadth: clean | The same assignment with a target as wide as the net inside a generate loop body is not reported.
// pair: generate-loop-body-width
module top(output reg [4:0] rw);
  wire [4:0] w = 5'd1;
  for (genvar g = 0; g < 1; ++g) begin : gen_assign
    initial rw = w;
  end
endmodule

// breadth: reports | The wide arm of a conditional expression is the one the instance takes: its width differs from the target's.
// pair: conditional-arm-taken
module leaf #(parameter bit KEEP = 1'b1)(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  assign y_o = KEEP ? wide_i : narrow_i;
endmodule
module top(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  leaf #(.KEEP(1'b1)) u (.wide_i(wide_i), .narrow_i(narrow_i), .y_o(y_o));
endmodule

// breadth: clean | The wide arm is one the instance does not take, and the arm it takes is as wide as the target: the instance assigns equal widths.
// pair: conditional-arm-taken
module leaf #(parameter bit KEEP = 1'b0)(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  assign y_o = KEEP ? wide_i : narrow_i;
endmodule
module top(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  leaf #(.KEEP(1'b0)) u (.wide_i(wide_i), .narrow_i(narrow_i), .y_o(y_o));
endmodule

// breadth: reports | The if branch holding the mismatched assignment is the one the instance takes.
// pair: if-branch-reached
module leaf #(parameter bit EN = 1'b1)(input logic [15:0] w, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = w;
  end
endmodule
module top(input logic [15:0] w, output logic [7:0] y);
  leaf #(.EN(1'b1)) u (.w(w), .y(y));
endmodule

// breadth: clean | The if branch holding the mismatched assignment is one the instance never takes (the compiler reports nothing there).
// pair: if-branch-reached
module leaf #(parameter bit EN = 1'b0)(input logic [15:0] w, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = w;
  end
endmodule
module top(input logic [15:0] w, output logic [7:0] y);
  leaf #(.EN(1'b0)) u (.w(w), .y(y));
endmodule
