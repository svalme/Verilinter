// breadth: reports | An instance omitting a declared port in its named connection list is reported.
// pair: unconnected-named-port
module child(input a, output b);
endmodule
module top;
  logic x;
  child u_child(.a(x));
endmodule

// breadth: clean | An instance connecting all declared ports by name is not reported.
// pair: unconnected-named-port
module child(input a, output b);
endmodule
module top;
  logic x, y;
  child u_child(.a(x), .b(y));
endmodule

// breadth: reports | An instance explicitly connecting an empty port list is reported.
// pair: empty-parentheses-port
module child(input a, output b);
endmodule
module top;
  logic x;
  child u_child(.a(x), .b());
endmodule

// breadth: clean | An instance connecting an expression to every port is not reported.
// pair: empty-parentheses-port
module child(input a, output b);
endmodule
module top;
  logic x, y;
  child u_child(.a(x), .b(y));
endmodule

// breadth: reports | An instance using positional connections with missing trailing ports is reported.
// pair: unconnected-positional-port
module child(input a, output b);
endmodule
module top;
  logic x;
  child u_child(x);
endmodule

// breadth: clean | An instance providing all positional port connections is not reported.
// pair: unconnected-positional-port
module child(input a, output b);
endmodule
module top;
  logic x, y;
  child u_child(x, y);
endmodule

// breadth: reports | An instance with an empty positional connection slot is reported.
module child(input a, output b);
endmodule
module top;
  logic x;
  child u_child(x, );
endmodule

// breadth: clean | An instance using wildcard dot-star connection satisfies port connections.
module child(input a, output b);
endmodule
module top;
  logic a, b;
  child u_child(.*);
endmodule

// breadth: clean | Instantiating a module with no declared ports is not reported.
module child;
endmodule
module top;
  child u_child();
endmodule

// breadth: reports | An omitted input port is reported: the input floats.
module child(input a, output b);
endmodule
module top;
  logic y;
  child u_child(.b(y));
endmodule

// breadth: reports | An omitted inout port is reported.
module child(inout io, input a);
endmodule
module top;
  logic x;
  child u_child(.a(x));
endmodule

// breadth: reports | An omitted port of an instance array is reported.
module child(input a, output b);
endmodule
module top;
  logic x;
  child u_child [1:0] (.a(x));
endmodule

// breadth: reports | An instance in a generate branch that the default parameters switch off is checked: its port list does not depend on a parameter value.
module child(input a, output b);
endmodule
module top #(parameter W = 4);
  logic x;
  if (W == 1) begin : g
    child u_child(.a(x));
  end
endmodule

// breadth: clean | An instance of a module with no visible definition has unknown ports and is not reported.
module top;
  logic x;
  undefined_mod u_m(.a(x));
endmodule

// breadth: gap | A wildcard connection leaves a port unconnected when the parent has no signal of that name, but the rule treats every port covered by `.*` as connected, so a floating port goes unreported.
module child(input a, output b);
endmodule
module top;
  child u_child(.*);
endmodule

// breadth: gap | A wildcard connection with only some matching signals leaves the others unconnected; the rule does not report them.
module child(input a, output b);
endmodule
module top;
  logic a;
  child u_child(.*);
endmodule

// breadth: clean | An input port that declares a default value and is left out of a named connection list is connected to the default, so it is not reported.
// pair: input-default
module child(input a = 1'b1, output b);
endmodule
module top;
  logic y;
  child u_child(.b(y));
endmodule

// breadth: reports | An input port with no default value left out of a named connection list is reported.
// pair: input-default
module child(input a, output b);
endmodule
module top;
  logic y;
  child u_child(.b(y));
endmodule

// breadth: clean | An input port that declares a default value and is left out is connected to the default, the case an empty named connection is compared with.
// pair: input-default-explicit
module child(input a = 1'b1, output b);
endmodule
module top;
  logic y;
  child u_child(.b(y));
endmodule

// breadth: reports | An input port that declares a default value but is written as an empty named connection is left unconnected and the default is not used, so it is reported.
// pair: input-default-explicit
module child(input a = 1'b1, output b);
endmodule
module top;
  logic y;
  child u_child(.a(), .b(y));
endmodule

// breadth: clean | An input port that declares a default value and is left off the end of a positional connection list is connected to the default.
// pair: input-default-positional
module child(output b, input a = 1'b1);
endmodule
module top;
  logic y;
  child u_child(y);
endmodule

// breadth: reports | An input port with no default value left off the end of a positional connection list is reported.
// pair: input-default-positional
module child(output b, input a);
endmodule
module top;
  logic y;
  child u_child(y);
endmodule

// breadth: clean | An input port that declares a default value and sits in a blank positional slot is connected to the default.
// pair: input-default-blank
module child(output b, input a = 1'b1, input c);
endmodule
module top;
  logic y;
  logic z;
  child u_child(y, , z);
endmodule

// breadth: reports | An input port with no default value in a blank positional slot is reported.
// pair: input-default-blank
module child(output b, input a, input c);
endmodule
module top;
  logic y;
  logic z;
  child u_child(y, , z);
endmodule

// breadth: clean | An output port that declares an initializer and is connected is not reported.
// pair: output-initializer
module child(input a, output logic b = 1'b0);
endmodule
module top;
  logic x;
  logic y;
  child u_child(.a(x), .b(y));
endmodule

// breadth: reports | An output port that declares an initializer and is left out is still reported: the initializer sets the variable's starting value and does not connect the output.
// pair: output-initializer
module child(input a, output logic b = 1'b0);
endmodule
module top;
  logic x;
  child u_child(.a(x));
endmodule
