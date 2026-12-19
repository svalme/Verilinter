// breadth: reports | A function input argument wider than its formal loses its upper bits on the call.
// pair: input-truncating-versus-extending
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [7:0] w8;
  logic [3:0] r4;
  initial r4 = f4(w8);
endmodule

// breadth: clean | The same call with the widths swapped extends the value; this rule reports only the lossy direction (`CALL_ARGUMENT_WIDTH_MISMATCH` reports this one).
// pair: input-truncating-versus-extending
module top;
  function automatic logic [7:0] f8(input logic [7:0] a);
    return a;
  endfunction
  logic [3:0] w4;
  logic [7:0] r8;
  initial r8 = f8(w4);
endmodule

// breadth: reports | A task output whose formal is wider than the variable it returns to loses its upper bits on the return.
// pair: output-truncating-versus-extending
module top;
  task automatic t_out(output logic [7:0] o);
    o = 8'hff;
  endtask
  logic [3:0] narrow;
  initial t_out(narrow);
endmodule

// breadth: clean | The same call with a formal narrower than the variable: the returned value is extended.
// pair: output-truncating-versus-extending
module top;
  task automatic t_out(output logic [3:0] o);
    o = 4'hf;
  endtask
  logic [7:0] wide;
  initial t_out(wide);
endmodule

// breadth: reports | An inout copies twice, so an argument wider than the formal loses bits on the way in.
// pair: inout-actual-wider
module top;
  task automatic t_io(inout logic [3:0] io);
    io = io + 4'd1;
  endtask
  logic [7:0] w8;
  initial t_io(w8);
endmodule

// breadth: clean | An inout argument as wide as the formal copies both ways without loss.
// pair: inout-actual-wider
module top;
  task automatic t_io(inout logic [3:0] io);
    io = io + 4'd1;
  endtask
  logic [3:0] w4;
  initial t_io(w4);
endmodule

// breadth: reports | An inout argument narrower than the formal loses bits on the way out: the other direction of the same mechanism.
// pair: inout-actual-narrower
module top;
  task automatic t_io(inout logic [7:0] io);
    io = io + 8'd1;
  endtask
  logic [3:0] w4;
  initial t_io(w4);
endmodule

// breadth: clean | The same call with an argument as wide as the formal.
// pair: inout-actual-narrower
module top;
  task automatic t_io(inout logic [7:0] io);
    io = io + 8'd1;
  endtask
  logic [7:0] w8;
  initial t_io(w8);
endmodule

// breadth: reports | A constant whose value needs more bits than the formal holds.
// pair: constant-that-fits
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = f4(8'd200);
endmodule

// breadth: clean | A wider constant whose value fits the formal loses no bit, so nothing is truncated (`CALL_ARGUMENT_WIDTH_MISMATCH` still reports the widths).
// pair: constant-that-fits
module top;
  function automatic logic [3:0] f4(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = f4(8'd5);
endmodule

// breadth: reports | An argument bound by name and wider than the formal it names.
// pair: named-argument
module top;
  function automatic logic [3:0] f(input logic [3:0] a);
    return a;
  endfunction
  logic [7:0] w8;
  logic [3:0] r4;
  initial r4 = f(.a(w8));
endmodule

// breadth: clean | The same named call with an argument as wide as the formal.
// pair: named-argument
module top;
  function automatic logic [3:0] f(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(.a(w4));
endmodule

// breadth: reports | A formal whose width comes from a parameter default is compared at that width.
// pair: parameterized-formal
module top #(parameter W = 2);
  function automatic logic [3:0] f(input logic [W-1:0] a);
    return a[1:0];
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(w4);
endmodule

// breadth: clean | The same function when the parameter default makes the formal wider than the argument.
// pair: parameterized-formal
module top #(parameter W = 8);
  function automatic logic [3:0] f(input logic [W-1:0] a);
    return a[3:0];
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(w4);
endmodule

// breadth: clean | A `ref` argument is passed by reference and copies nothing: the language requires equivalent types there.
module top;
  function automatic logic [3:0] f(ref logic [3:0] a);
    return a;
  endfunction
  logic [3:0] w4;
  logic [3:0] r4;
  initial r4 = f(w4);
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
