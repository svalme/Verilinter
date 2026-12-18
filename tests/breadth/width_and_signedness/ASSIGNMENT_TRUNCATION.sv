// breadth: reports | A plain signal wider than its target loses its upper bits.
// pair: truncating-versus-extending
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a;
endmodule

// breadth: clean | The same assignment with the widths swapped extends the value; this rule reports only the lossy direction.
// pair: truncating-versus-extending
module top(input wire [3:0] a, output wire [7:0] o);
  assign o = a;
endmodule

// breadth: clean | A right-hand side exactly as wide as its target.
module top(input wire [3:0] a, output wire [3:0] o);
  assign o = a;
endmodule

// breadth: reports | A declarator initializer wider than the declared net.
module top(input wire [7:0] a);
  wire [3:0] o = a;
endmodule

// breadth: reports | A vector assigned to a one-bit target.
module top(input wire [7:0] a, output wire o);
  assign o = a;
endmodule

// breadth: reports | A part-select that is wider than the target.
// pair: select-width
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a[7:2];
endmodule

// breadth: clean | A part-select exactly as wide as the target.
// pair: select-width
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a[7:4];
endmodule

// breadth: reports | A concatenation whose parts add up to more than the target.
module top(input wire [3:0] a, b, output wire [3:0] o);
  assign o = {a, b};
endmodule

// breadth: reports | A replication wider than the target.
module top(input wire a, output wire [3:0] o);
  assign o = {8{a}};
endmodule

// breadth: reports | A source whose width comes from a parameter default is compared at that width.
module top #(parameter W = 8)(input wire [W-1:0] a, output wire [3:0] o);
  assign o = a;
endmodule

// breadth: clean | A source and a target that both take their width from the same parameter.
module top #(parameter W = 8)(input wire [W-1:0] a, output wire [W-1:0] o);
  assign o = a;
endmodule

// breadth: reports | A conditional expression takes the width of its widest branch.
module top(input wire s, input wire [7:0] a, input wire [3:0] b, output wire [3:0] o);
  assign o = s ? a : b;
endmodule

// breadth: reports | A shifted operand that is already wider than the target loses bits.
// pair: shift-operand-width
module top(input wire [7:0] r, output wire [3:0] o);
  assign o = r << 1;
endmodule

// breadth: clean | A left shift of a narrower operand is sized by the target, so the wider target holds the result.
// pair: shift-operand-width
module top(input wire [3:0] a, output wire [7:0] o);
  assign o = a << 2;
endmodule

// breadth: reports | A signedness cast keeps the operand width, so narrowing through it still truncates.
// pair: cast-direction
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = $signed(a);
endmodule

// breadth: clean | A signedness cast that widens a value on purpose.
// pair: cast-direction
module top(input wire [3:0] a, output wire [7:0] o);
  assign o = $signed(a);
endmodule

// breadth: reports | A sized literal wider than the target.
module top(output wire [3:0] o);
  assign o = 8'hFF;
endmodule

// breadth: clean | An unsized literal and an unsized fill literal have no width of their own, so they fit any target.
module top(output wire o, output wire [3:0] p);
  assign o = 1;
  assign p = '0;
endmodule

// breadth: reports | A 32-bit integer variable assigned to a narrow register.
module top(output logic [1:0] o);
  integer k;
  always_comb begin
    k = 1;
    o = k;
  end
endmodule

// breadth: reports | A 32-bit typed parameter assigned to a narrow net, with a value that does not fit it.
module top #(parameter int P = 300)(output wire [3:0] o);
  assign o = P;
endmodule

// breadth: reports | An element of an unpacked array that is wider than the target.
module top(output wire [7:0] x, input logic [15:0] one [4]);
  assign x = one[1];
endmodule

// breadth: reports | The target is a part-select, so its width is the selected range.
module top(input wire [7:0] a, output wire [7:0] o);
  assign o[3:0] = a;
endmodule

// breadth: reports | A concatenated target is as wide as its parts together, and the right-hand side is wider.
module top(input wire [15:0] a, output wire [3:0] x, y);
  assign {x, y} = a;
endmodule

// breadth: clean | A concatenated target as wide as the right-hand side.
module top(input wire [7:0] a, output wire [3:0] x, y);
  assign {x, y} = a;
endmodule

// breadth: reports | A nonblocking assignment in a clocked block is checked like a continuous one.
module top(input logic clk, input logic [7:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o <= a;
endmodule

// breadth: reports | A compound `+=` is `o = o + a`, sized to the wider operand, so a wider `a` loses its upper bits going back into `o`.
// pair: compound-operator
module top(input logic clk, input logic [7:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o += a;
endmodule

// breadth: clean | A compound shift: the amount is self-determined, the result has the width of the target, so a wider amount truncates nothing.
// pair: compound-operator
module top(input logic clk, input logic [7:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o <<= a;
endmodule

// breadth: reports | A compound bitwise `&=` with a wider operand is sized to the wider operand and truncated into the target.
// pair: compound-operand-width
module top(input logic clk, input logic [7:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o &= a;
endmodule

// breadth: clean | The same compound assignment with a narrower operand: the operand is extended inside the operation and nothing is lost.
// pair: compound-operand-width
module top(input logic clk, input logic [1:0] a, output logic [3:0] o);
  always_ff @(posedge clk) o &= a;
endmodule

// breadth: reports | A generate branch that the default parameter values select is checked.
// pair: generate-branch-selected
module top #(parameter W = 4)(input wire [W-1:0] d, output wire o);
  if (W == 4) begin : g
    assign o = d;
  end
endmodule

// breadth: clean | A generate branch that the default parameter values switch off is not checked; its width belongs to another parameter value.
// pair: generate-branch-selected
module top #(parameter W = 4)(input wire [W-1:0] d, output wire o);
  if (W == 1) begin : g
    assign o = d;
  end
endmodule

// breadth: reports | A plain name wider than the target.
module top(input wire [7:0] a, b, output wire [3:0] o);
  assign o = b;
endmodule

// breadth: reports | An addition of wide operands into a narrow target is computed at the width of its widest operand and loses bits at the target; ARITHMETIC_RESULT_TRUNCATION reports the same assignment.
module top(input wire [7:0] a, b, output wire [3:0] o);
  assign o = a + b;
endmodule

// breadth: reports | A bitwise expression of wide operands is computed at their width and loses bits at the target.
module top(input wire [7:0] a, b, output wire [3:0] o);
  assign o = a & b;
endmodule

// breadth: clean | Operators whose result is one bit never exceed a one-bit target.
module top(input wire [7:0] a, b, output wire r, e, s);
  assign r = &a;
  assign e = a == b;
  assign s = a[3];
endmodule

// breadth: reports | The return width of a function call is the width slang gives it, so a result wider than the target is reported.
// pair: function-call-width
module top(input wire x, output wire [3:0] o);
  function automatic [7:0] f(input y);
    f = 8'h1;
  endfunction
  assign o = f(x);
endmodule

// breadth: reports | A right shift by a variable amount can drop non-zero bits, so the narrowing is reported.
module top(input wire [7:0] r, input wire [2:0] n, output wire [3:0] o);
  assign o = r >> n;
endmodule

// breadth: reports | A right shift by a constant smaller than the bits dropped still loses data.
module top(input wire [7:0] r, output wire [3:0] o);
  assign o = r >> 2;
endmodule

// breadth: overreport | A right shift by a constant at least as large as the bits dropped leaves those bits zero, so nothing is lost; the rule still reports it.
module top(input wire [7:0] r, output wire [3:0] o);
  assign o = r >> 4;
endmodule

// breadth: clean | A function result of the target's width is not reported.
// pair: function-call-width
module top(input wire x, output wire [7:0] o);
  function automatic [7:0] f(input y);
    f = 8'h1;
  endfunction
  assign o = f(x);
endmodule

// breadth: reports | A cast to a width gives the expression that width, so a 16-bit cast assigned to an 8-bit target is reported.
// pair: cast-width
module top(input logic [3:0] b, output logic [7:0] o);
  assign o = 16'(b);
endmodule

// breadth: clean | A cast to the target's width is not reported.
// pair: cast-width
module top(input logic [3:0] b, output logic [7:0] o);
  assign o = 8'(b);
endmodule

// breadth: reports | A package constant is sized by its declared width, so a 12-bit package constant assigned to an 8-bit target is reported.
// pair: package-constant-width
package pk;
  localparam logic [11:0] WIDE = 12'd500;
endpackage
module top(output logic [7:0] o);
  assign o = pk::WIDE;
endmodule

// breadth: clean | A package constant assigned to a target of its declared width is not reported.
// pair: package-constant-width
package pk;
  localparam logic [11:0] WIDE = 12'd500;
endpackage
module top(output logic [11:0] o);
  assign o = pk::WIDE;
endmodule

// breadth: reports | An enum member takes the width of the enum's base type, so a member of a 12-bit enum assigned to an 8-bit target is reported.
// pair: enum-member-width
module top(output logic [7:0] o);
  typedef enum logic [11:0] {E0, E1 = 12'd900} e_t;
  assign o = E1;
endmodule

// breadth: clean | An enum member assigned to a target of the enum's base width is not reported.
// pair: enum-member-width
module top(output logic [11:0] o);
  typedef enum logic [11:0] {E0, E1 = 12'd900} e_t;
  assign o = E1;
endmodule

// breadth: reports | An enum written with no base type has the base type `int`, so its 32-bit member assigned to an 8-bit target is truncated and reported.
// pair: default-enum-member-width
module top(output logic [7:0] o);
  typedef enum {D0, D1 = 300} d_t;
  assign o = D1;
endmodule

// breadth: clean | A member of an enum with no base type assigned to a 32-bit target is not reported.
// pair: default-enum-member-width
module top(output logic [31:0] o);
  typedef enum {D0, D1 = 300} d_t;
  assign o = D1;
endmodule

// breadth: reports | A localparam declared with a width is sized by it, so a 12-bit localparam assigned to an 8-bit target is reported.
// pair: localparam-declared-width
module top(output logic [7:0] o);
  localparam logic [11:0] LIMIT = 12'd900;
  assign o = LIMIT;
endmodule

// breadth: clean | A localparam declared with a width assigned to a target of that width is not reported.
// pair: localparam-declared-width
module top(output logic [11:0] o);
  localparam logic [11:0] LIMIT = 12'd900;
  assign o = LIMIT;
endmodule

// breadth: reports | A value wider than an element of a typedef'd unpacked array is truncated and reported.
// pair: typedef-array-element-target
module top(input longint unsigned n);
  typedef int unsigned list_t [2][3];
  list_t a;
  always_comb a[0][1] = n;
endmodule

// breadth: clean | A value of the element's width assigned to an element of a typedef'd unpacked array is not reported.
// pair: typedef-array-element-target
module top(input int unsigned n);
  typedef int unsigned list_t [2][3];
  list_t a;
  always_comb a[0][1] = n;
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

// breadth: reports | A bitwise operation with an unsized literal has no width of its own, but its variable operand is already wider than the target, so the upper bits are lost whatever the literal is.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = a & 1;
endmodule

// breadth: reports | A signedness cast around a sum with an unsized literal has the width of the sum, which the unsized literal makes wider than the target, so the cast value is truncated (the arithmetic rule leaves a value whose own width is already the wider one to this rule).
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = $signed(a + 1);
endmodule

// breadth: reports | A keyword signedness cast keeps the operand width, so narrowing through it still truncates.
module top(input wire [7:0] a, output wire [3:0] o);
  assign o = signed'(a);
endmodule

// breadth: reports | The wide arm of a conditional expression is the one the instance takes: the value loses its upper bits.
// pair: conditional-arm-taken
module leaf #(parameter bit KEEP = 1'b1)(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  assign y_o = KEEP ? wide_i : narrow_i;
endmodule
module top(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  leaf #(.KEEP(1'b1)) u (.wide_i(wide_i), .narrow_i(narrow_i), .y_o(y_o));
endmodule

// breadth: clean | The wide arm is the one the instance does not take: the narrow arm is extended and cut back, and no bit is lost (the compiler reports no truncation either).
// pair: conditional-arm-taken
module leaf #(parameter bit KEEP = 1'b0)(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  assign y_o = KEEP ? wide_i : narrow_i;
endmodule
module top(input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  leaf #(.KEEP(1'b0)) u (.wide_i(wide_i), .narrow_i(narrow_i), .y_o(y_o));
endmodule

// breadth: reports | The condition is a runtime signal, so either arm can be taken and the wide one can lose bits.
module top(input logic sel_i, input logic [15:0] wide_i, input logic [7:0] narrow_i, output logic [7:0] y_o);
  assign y_o = sel_i ? wide_i : narrow_i;
endmodule

// breadth: reports | The if branch holding the wide assignment is the one the instance takes.
// pair: if-branch-taken
module leaf #(parameter bit EN = 1'b1)(input logic [15:0] wide_i, output logic [7:0] y_o);
  always_comb begin
    y_o = 8'd0;
    if (EN) y_o = wide_i;
  end
endmodule
module top(input logic [15:0] wide_i, output logic [7:0] y_o);
  leaf #(.EN(1'b1)) u (.wide_i(wide_i), .y_o(y_o));
endmodule

// breadth: clean | The if branch holding the wide assignment is one the instance never takes (the compiler reports no truncation there).
// pair: if-branch-taken
module leaf #(parameter bit EN = 1'b0)(input logic [15:0] wide_i, output logic [7:0] y_o);
  always_comb begin
    y_o = 8'd0;
    if (EN) y_o = wide_i;
  end
endmodule
module top(input logic [15:0] wide_i, output logic [7:0] y_o);
  leaf #(.EN(1'b0)) u (.wide_i(wide_i), .y_o(y_o));
endmodule

// breadth: clean | The else branch holds the wide assignment and the instance takes the if branch.
// pair: else-branch-taken
module leaf #(parameter bit EN = 1'b1)(input logic [15:0] wide_i, output logic [7:0] y_o);
  always_comb begin
    if (EN) y_o = 8'd0;
    else y_o = wide_i;
  end
endmodule
module top(input logic [15:0] wide_i, output logic [7:0] y_o);
  leaf #(.EN(1'b1)) u (.wide_i(wide_i), .y_o(y_o));
endmodule

// breadth: reports | The else branch holds the wide assignment and the instance takes it.
// pair: else-branch-taken
module leaf #(parameter bit EN = 1'b0)(input logic [15:0] wide_i, output logic [7:0] y_o);
  always_comb begin
    if (EN) y_o = 8'd0;
    else y_o = wide_i;
  end
endmodule
module top(input logic [15:0] wide_i, output logic [7:0] y_o);
  leaf #(.EN(1'b0)) u (.wide_i(wide_i), .y_o(y_o));
endmodule

// breadth: reports | A case item the constant selector does not match is still reported: the compiler reports its truncation too.
module leaf #(parameter int SEL = 0)(input logic [15:0] wide_i, output logic [7:0] y_o);
  always_comb begin
    y_o = 8'd0;
    case (SEL)
      1: y_o = wide_i;
      default: y_o = 8'd0;
    endcase
  end
endmodule
module top(input logic [15:0] wide_i, output logic [7:0] y_o);
  leaf #(.SEL(0)) u (.wide_i(wide_i), .y_o(y_o));
endmodule

// breadth: reports | A parameter wider than the target whose value does not fit in the target: the upper bits are lost.
// pair: constant-value-fits
module leaf #(parameter int V = 300)(output logic [3:0] y_o);
  assign y_o = V;
endmodule
module top(output logic [3:0] y_o);
  leaf #(.V(300)) u (.y_o(y_o));
endmodule

// breadth: clean | A parameter as wide as an int whose value fits in the 4-bit target: no bit is lost (the compiler reports nothing).
// pair: constant-value-fits
module leaf #(parameter int V = 3)(output logic [3:0] y_o);
  assign y_o = V;
endmodule
module top(output logic [3:0] y_o);
  leaf #(.V(3)) u (.y_o(y_o));
endmodule

// breadth: reports | A negative constant does not fit an unsigned target: its upper bits are ones that are cut off.
// pair: constant-value-sign
module leaf #(parameter int V = -1)(output logic [3:0] y_o);
  assign y_o = V;
endmodule
module top(output logic [3:0] y_o);
  leaf #(.V(-1)) u (.y_o(y_o));
endmodule

// breadth: clean | The same parameter with a non-negative value that fits.
// pair: constant-value-sign
module leaf #(parameter int V = 1)(output logic [3:0] y_o);
  assign y_o = V;
endmodule
module top(output logic [3:0] y_o);
  leaf #(.V(1)) u (.y_o(y_o));
endmodule

// breadth: reports | A wide signal whose value is not a constant is reported whatever it holds.
module top(input logic [31:0] v_i, output logic [3:0] y_o);
  assign y_o = v_i;
endmodule
