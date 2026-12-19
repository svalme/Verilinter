// breadth: reports | A function input argument wider than its formal.
// pair: function-input-wider
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [7:0] w8;
  logic [3:0] r4;
  initial r4 = f4(w8);
endmodule

// breadth: clean | The same call with an argument as wide as its formal.
// pair: function-input-wider
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f4(w4);
endmodule

// breadth: reports | A function input argument narrower than its formal: the value is extended, and the width still differs.
// pair: function-input-narrower
module top;
  function automatic logic [7:0] f8(input logic [7:0] a);
    return a;
  endfunction
  logic [3:0] w4;
  logic [7:0] r8;
  initial r8 = f8(w4);
endmodule

// breadth: clean | The same call with an argument as wide as its formal.
// pair: function-input-narrower
module top;
  function automatic logic [7:0] f8(input logic [7:0] a);
    return a;
  endfunction
  logic [7:0] w8;
  logic [7:0] r8;
  initial r8 = f8(w8);
endmodule

// breadth: reports | A task output argument whose formal is wider than the variable it returns to.
// pair: task-output-wider-formal
module top;
  task automatic t_out(output logic [7:0] o);
    o = 8'hff;
  endtask
  logic [3:0] narrow;
  initial t_out(narrow);
endmodule

// breadth: clean | The same call with a variable as wide as the formal.
// pair: task-output-wider-formal
module top;
  task automatic t_out(output logic [7:0] o);
    o = 8'hff;
  endtask
  logic [7:0] wide;
  initial t_out(wide);
endmodule

// breadth: reports | A task output argument whose formal is narrower than the variable it returns to.
// pair: task-output-narrower-formal
module top;
  task automatic t_out(output logic [3:0] o);
    o = 4'hf;
  endtask
  logic [7:0] wide;
  initial t_out(wide);
endmodule

// breadth: clean | The same call with a variable as wide as the formal.
// pair: task-output-narrower-formal
module top;
  task automatic t_out(output logic [3:0] o);
    o = 4'hf;
  endtask
  logic [3:0] narrow;
  initial t_out(narrow);
endmodule

// breadth: reports | A task inout argument wider than its formal: the value is copied in at one width and out at the other.
// pair: task-inout
module top;
  task automatic t_io(inout logic [3:0] io);
    io = io + 4'd1;
  endtask
  logic [7:0] w8;
  initial t_io(w8);
endmodule

// breadth: clean | The same call with an argument as wide as the formal.
// pair: task-inout
module top;
  task automatic t_io(inout logic [3:0] io);
    io = io + 4'd1;
  endtask
  logic [3:0] w4;
  initial t_io(w4);
endmodule

// breadth: reports | A package function input argument wider than its formal.
// pair: package-function
package pkg;
  function automatic logic [3:0] pkg_f(input logic [3:0] a);
    return a;
  endfunction
endpackage

module top;
  logic [7:0] w8;
  logic [3:0] r4;
  initial r4 = pkg::pkg_f(w8);
endmodule

// breadth: clean | The same call with an argument as wide as its formal.
// pair: package-function
package pkg;
  function automatic logic [3:0] pkg_f(input logic [3:0] a);
    return a;
  endfunction
endpackage

module top;
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = pkg::pkg_f(w4);
endmodule

// breadth: reports | An argument bound by name is judged against the formal it names, whatever its position.
// pair: named-argument
module top;
  function automatic logic [3:0] f(input logic [7:0] wide, input logic [3:0] narrow);
    return wide[3:0] + narrow;
  endfunction
  logic [7:0] w8;
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(.narrow(w8), .wide(w8));
endmodule

// breadth: clean | The same call with each name bound to an argument as wide as its formal.
// pair: named-argument
module top;
  function automatic logic [3:0] f(input logic [7:0] wide, input logic [3:0] narrow);
    return wide[3:0] + narrow;
  endfunction
  logic [7:0] w8;
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(.narrow(w4), .wide(w8));
endmodule

// breadth: reports | The value a function returns is the argument of the next call and is judged at its own width.
// pair: nested-call
module top;
  function automatic logic [7:0] inner8(input logic [7:0] a);
    return a;
  endfunction
  function automatic logic [3:0] outer4(input logic [3:0] b);
    return b;
  endfunction
  logic [7:0] in8;
  logic [3:0] r4;
  initial r4 = outer4(inner8(in8));
endmodule

// breadth: clean | The same nesting with a returned value as wide as the formal that takes it.
// pair: nested-call
module top;
  function automatic logic [3:0] inner4(input logic [3:0] a);
    return a;
  endfunction
  function automatic logic [3:0] outer4(input logic [3:0] b);
    return b;
  endfunction
  logic [3:0] in4;
  logic [3:0] r4;
  initial r4 = outer4(inner4(in4));
endmodule

// breadth: reports | A call in a continuous assignment is judged like a call in a procedural block.
// pair: continuous-assignment
module top(input logic [7:0] in_data, output logic [3:0] out_data);
  function automatic logic [3:0] f_sub(input logic [3:0] a);
    return a;
  endfunction
  assign out_data = f_sub(in_data);
endmodule

// breadth: clean | The same continuous assignment with an argument as wide as the formal.
// pair: continuous-assignment
module top(input logic [3:0] in_data, output logic [3:0] out_data);
  function automatic logic [3:0] f_sub(input logic [3:0] a);
    return a;
  endfunction
  assign out_data = f_sub(in_data);
endmodule

// breadth: reports | A formal whose width comes from a parameter default is compared at that width.
// pair: parameterized-formal
module top #(parameter W = 8);
  function automatic logic [3:0] f(input logic [W-1:0] a);
    return a[3:0];
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(w4);
endmodule

// breadth: clean | The same function when the parameter default makes the formal as wide as the argument.
// pair: parameterized-formal
module top #(parameter W = 4);
  function automatic logic [3:0] f(input logic [W-1:0] a);
    return a[3:0];
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(w4);
endmodule

// breadth: reports | A sum is sized at the formal, so only an operand wider than the formal makes the argument differ.
// pair: sum-sized-at-the-formal
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] a4;
  logic [7:0] b8;
  logic [3:0] r4;
  initial r4 = f4(a4 + b8);
endmodule

// breadth: clean | The same sum of operands no wider than the formal: the result is sized at the formal (a lost carry is the capacity rule's, not this one's).
// pair: sum-sized-at-the-formal
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] a4, b4;
  logic [3:0] r4;
  initial r4 = f4(a4 + b4);
endmodule

// breadth: reports | A sized literal wider than the formal has a width of its own: `CALL_ARGUMENT_TRUNCATION` leaves it alone when its value fits, this rule does not.
// pair: sized-literal
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = f4(8'd5);
endmodule

// breadth: clean | An unsized literal has no width of its own and fills the formal.
// pair: sized-literal
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = f4(5);
endmodule

// breadth: reports | A call the instance reaches is judged.
// pair: constant-guard
module top #(parameter ENABLE = 1);
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [7:0] w8;
  logic [3:0] r4;
  initial begin
    r4 = 4'd0;
    if (ENABLE) r4 = f4(w8);
  end
endmodule

// breadth: clean | The same call under a condition that is constant false in every instance: it is never reached, so it is not judged there.
// pair: constant-guard
module top #(parameter ENABLE = 0);
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [7:0] w8;
  logic [3:0] r4;
  initial begin
    r4 = 4'd0;
    if (ENABLE) r4 = f4(w8);
  end
endmodule

// breadth: clean | An argument the call leaves out takes the default the callee declares, and no argument is written for it.
module top;
  function automatic logic [3:0] f(input logic [3:0] a, input logic [7:0] b = 8'd1);
    return a + b[3:0];
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(w4);
endmodule

// breadth: clean | A system function declares no formal, so its argument is not compared with one.
module top;
  logic [7:0] w8;
  logic [3:0] r4;
  initial r4 = $clog2(w8);
endmodule

// breadth: clean | A formal that is not an integral vector has no bit width to compare.
module top;
  function automatic real fr(input real a);
    return a;
  endfunction
  real rv;
  initial rv = fr(rv);
endmodule

// breadth: clean | A call in a generate branch that the parameter switches off in every instance is not elaborated, so it is not judged.
module top #(parameter ENABLE = 0);
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [7:0] w8;
  logic [3:0] r4;
  generate if (ENABLE) begin : g
    always_comb r4 = f4(w8);
  end endgenerate
endmodule
